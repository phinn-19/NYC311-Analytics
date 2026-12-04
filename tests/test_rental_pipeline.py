"""Offline acceptance cases; fixtures are synthetic and never become project data."""
import ast
import copy
import json
from dataclasses import asdict
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock, MagicMock, patch

import pandas as pd
import requests

from src.rental_collect import COLUMNS, CompareScope, NYCClient, collect, session_with_retry
from src.rental_quality import clean_profile
from src.load_rental_clean import can_resume, capacity, source_hash, publish, sync, fence, require_backfill, initialized_scopes, store_page, save_raw_parquet, report, SAFE_BYTES

ROOT = Path(__file__).resolve().parents[1]


def fixture(key="1", **changes):
    record = dict.fromkeys(COLUMNS)
    record.update(unique_key=key, created_date="2026-01-02T03:04:05.000",
                  complaint_type="HEAT/HOT WATER", bbl="3049810001", borough="BROOKLYN",
                  incident_address="1415 NEW YORK AVENUE", status="Open", incident_zip="01234")
    record.update(changes)
    return record


def dashboard_helpers():
    tree = ast.parse((ROOT / "dashboard/app.py").read_text(encoding="utf-8"))
    names = {"normalize_compare_address", "compare_scope_matches", "compare_coverage", "compare_summary", "compare_monthly",
             "compare_colors", "compare_findings", "compare_timeline", "compare_default_frequency", "compare_empty_message",
             "historical_filter", "historical_mix", "historical_monthly", "historical_area_table",
             "historical_contribution", "historical_seasonality", "historical_seasonal_contrast", "historical_closure_stats",
             "compare_geo_published", "compare_geography", "compare_scope_description"}
    namespace = {"pd": pd, "NO_MATCH_MESSAGE": "Chưa thấy phản ánh phù hợp với bộ lọc này. Hãy thử đổi thời gian hoặc nhóm vấn đề.",
                 "NYC_BOROUGHS": {b:b.title() for b in ["MANHATTAN","BROOKLYN","QUEENS","BRONX","STATEN ISLAND"]},
                 "PROBLEM_TYPES": dict.fromkeys(["HEAT/HOT WATER","Noise - Residential","UNSANITARY CONDITION","PLUMBING"]),
                 "TEAL": "teal", "BLUE": "blue", "AMBER": "orange", "HISTORY_TYPE_NAMES": {}}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "dashboard_helpers", "exec"), namespace)
    return namespace


class QualityTests(unittest.TestCase):
    def test_missing_address_bbl_never_inferred(self):
        df, audit, _, _ = clean_profile(pd.DataFrame([fixture(incident_address=None, bbl=None,
                                                                  street_name="NEW YORK AVENUE")]))
        self.assertTrue(pd.isna(df.iloc[0].incident_address))
        self.assertTrue(pd.isna(df.iloc[0].bbl))
        self.assertTrue(pd.isna(df.iloc[0].location_key))
        self.assertEqual(audit["missing_incident_address_raw"], 1)

    def test_whitespace_and_zip_preserved(self):
        df, _, _, _ = clean_profile(pd.DataFrame([fixture(incident_address=" 1415  new york avenue ")]))
        self.assertEqual(df.iloc[0].address_normalized, "1415 NEW YORK AVENUE")
        self.assertEqual(df.iloc[0].incident_address, "1415  new york avenue")
        self.assertEqual(df.iloc[0].incident_zip, "01234")

    def test_bbl_multiple_addresses_and_alias_evidence(self):
        rows = [fixture(), fixture("2", incident_address="1415 NY AVENUE"),
                fixture("3", incident_address="1417 NEW YORK AVENUE")]
        df, audit, bbl, _ = clean_profile(pd.DataFrame(rows))
        self.assertEqual(df.location_key.nunique(), 3)
        self.assertEqual(bbl.iloc[0].distinct_addresses, 3)
        self.assertEqual(len(audit["address_alias_candidates"]), 1)
        self.assertEqual(audit["address_alias_candidates"][0]["decision"], "separate_pending_verification")

    def test_alias_requires_same_borough_and_bbl(self):
        _, audit, _, _ = clean_profile(pd.DataFrame([
            fixture(), fixture("2", incident_address="1415 NY AVENUE", borough="QUEENS")]))
        self.assertEqual(audit["address_alias_candidates"], [])

    def test_identical_duplicate_removed_conflicting_descriptor_rejected(self):
        row = fixture()
        df, audit, _, _ = clean_profile(pd.DataFrame([row, row]))
        self.assertEqual(len(df), 1)
        self.assertEqual(audit["duplicate_unique_keys"], 1)
        with self.assertRaises(ValueError):
            clean_profile(pd.DataFrame([row, dict(row, descriptor="changed")]))

    def test_bad_date_cannot_publish(self):
        row = fixture(created_date="not-a-date")
        conn = Mock()
        with self.assertRaises(ValueError):
            publish(conn, CompareScope(), "owner", "run", [row], {"expected_rows": 1}, SAFE_BYTES)
        conn.transaction.assert_not_called()

    def test_empty_scope_is_valid_not_synthetic(self):
        df, audit, _, _ = clean_profile(pd.DataFrame(columns=COLUMNS))
        self.assertTrue(df.empty)
        self.assertEqual(audit["clean_rows"], 0)


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.scope = CompareScope(end_exclusive="2027-02-01T00:00:00")
        self.plan = {"within_record_limit": True, "expected_rows": 2, "source": {"generation": 12}}
        self.client = Mock()
        self.client.count.return_value = 2
        self.client.metadata.return_value = {"generation": 12}

    def test_full_pagination_with_new_2027_request(self):
        self.client.page.side_effect = [[fixture()], [fixture("2", created_date="2027-01-01T01:00:00.000")], []]
        df, manifest = collect(self.client, self.scope, self.plan)
        self.assertEqual(len(df), 2)
        self.assertEqual(manifest["source_count_after"], 2)
        self.assertIn("2027-02-01", self.scope.where())
        self.assertEqual(self.client.page.call_args_list[1].args[1], ("2026-01-02T03:04:05.000", "1"))

    def test_partial_and_duplicate_download_rejected(self):
        for pages in ([[fixture()], []], [[fixture(), fixture()], []]):
            with self.subTest(pages=pages):
                self.client.page.side_effect = pages
                with self.assertRaises(RuntimeError):
                    collect(self.client, self.scope, self.plan)

    def test_source_drift_rejected(self):
        self.client.page.side_effect = [[fixture(), fixture("2")], []]
        self.client.metadata.return_value = {"generation": 13}
        with self.assertRaises(RuntimeError):
            collect(self.client, self.scope, self.plan)

    def test_api_failure_propagates_without_result(self):
        self.client.page.side_effect = requests.HTTPError("synthetic 503")
        with self.assertRaises(requests.HTTPError):
            collect(self.client, self.scope, self.plan)

    def test_no_download_when_record_limit_exceeded(self):
        with self.assertRaises(ValueError):
            collect(self.client, self.scope, dict(self.plan, within_record_limit=False))
        self.client.page.assert_not_called()

    def test_retry_configuration_includes_network_429_503(self):
        retry = session_with_retry().get_adapter("https://").max_retries
        self.assertGreaterEqual(retry.connect, 4)
        self.assertGreaterEqual(retry.read, 4)
        self.assertIn(429, retry.status_forcelist)
        self.assertIn(503, retry.status_forcelist)

    def test_keyset_predicate_preserves_cursor_and_quotes(self):
        client = NYCClient(session=Mock())
        client.query = Mock(return_value=[])
        client.page(self.scope, ("2026-01-02T03:04:05.123", "ABC'1"), page_size=2)
        query = client.query.call_args.args[0]
        self.assertNotIn("$offset", query)
        self.assertIn("ABC''1", query["$where"])
        self.assertIn("03:04:05.123", query["$where"])

    def test_metadata_missing_required_field_fails(self):
        client = NYCClient(session=Mock())
        client.session.get.return_value.json.return_value = {"rowsUpdatedAt": 1, "columns": []}
        with self.assertRaises(ValueError):
            client.metadata()


class SyncTests(unittest.TestCase):
    def test_report_verifies_source_exclusions_and_actual_membership(self):
        coverage = [{"scope_id": "geo-v2-test", "status": "complete", "backfill_completed_at": "2026-11-17",
                     "expected_rows": 2, "actual_rows": 1, "address_count": 1,
                     "quality": {"source_rows": 2, "published_rows": 1, "excluded_address_rows": 1}}]
        metric_rows = [{"scope_id": "geo-v2-test", "requests": 1, "addresses": 1}]
        def execute(sql, *args):
            result = MagicMock()
            if "FROM public.nyc311_rental_coverage" in sql:
                result.fetchall.return_value = coverage
            elif "GROUP BY m.scope_id" in sql:
                result.__iter__.return_value = iter(metric_rows)
            else:
                result.fetchall.return_value = []
                result.fetchone.return_value = {"n": 123}
            return result
        conn = MagicMock()
        conn.execute.side_effect = execute
        self.assertTrue(report(conn)["verification"]["passed"])
        metric_rows[0]["requests"] = 0
        self.assertFalse(report(conn)["verification"]["passed"])
        coverage.clear()
        self.assertFalse(report(conn)["verification"]["passed"])

    def test_raw_parquet_is_complete_and_immutable_across_resume(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "raw.parquet"
            raw = [fixture(), fixture("2", incident_address=None)]
            save_raw_parquet(raw, path, "owner")
            self.assertEqual(len(pd.read_parquet(path)), 2)
            self.assertEqual(set(pd.read_parquet(path).columns), set(COLUMNS))
            original = path.read_bytes()
            save_raw_parquet(raw, path, "owner2")
            self.assertEqual(path.read_bytes(), original)
            with self.assertRaises(AssertionError):
                save_raw_parquet([fixture(status="Closed"), raw[1]], path, "owner3")
            self.assertEqual(path.read_bytes(), original)

    def test_geographic_default_is_entire_zip_not_pilot_bbls(self):
        scope = CompareScope(end_exclusive="2027-01-01")
        self.assertEqual(scope.bbls, ())
        self.assertEqual(scope.boroughs, ("QUEENS",))
        self.assertEqual(scope.incident_zips, ("11377",))
        self.assertIn("incident_zip IN ('11377')", scope.where())
        self.assertNotIn("bbl IN", scope.where())

    def test_schedule_before_backfill_never_calls_api(self):
        conn, client = Mock(), Mock()
        conn.execute.return_value.fetchone.return_value = {"table_name": None}
        with self.assertRaises(ValueError):
            sync(conn, client, CompareScope())
        self.assertEqual(client.mock_calls, [])

    def test_failed_backfill_or_changed_scope_does_not_enable_schedule(self):
        for row in (None,):
            conn = Mock()
            conn.execute.return_value.fetchone.side_effect = [{"table_name": "coverage"}, {"exists": 1}, row]
            with self.assertRaises(ValueError):
                require_backfill(conn, "different-geographic-scope")

    def test_lost_lease_blocks_stale_publication(self):
        conn = Mock()
        conn.execute.return_value.fetchone.return_value = None
        with self.assertRaises(RuntimeError):
            fence(conn, "scope", "expired-owner")

    def test_page_checkpoint_is_committed_with_raw_payload(self):
        conn = MagicMock()
        conn.execute.return_value.__iter__.return_value = iter([])
        conn.execute.return_value.fetchone.return_value = {"n": 1}
        with patch("src.load_rental_clean.fence"), patch("src.load_rental_clean.capacity"):
            store_page(conn, CompareScope(), "owner", "run", [fixture()], ["2026-01-02", "1"], 1, SAFE_BYTES)
        conn.cursor.return_value.__enter__.return_value.executemany.assert_called_once()
        self.assertTrue(any("SET cursor=" in call.args[0] for call in conn.execute.call_args_list))

    def test_invalid_address_retained_in_raw_but_not_upserted(self):
        raw = [fixture(bbl=None), fixture("2", incident_address=None)]
        scope = CompareScope(boroughs=("BROOKLYN",), incident_zips=("01234",))
        conn = MagicMock()
        conn.execute.return_value.__iter__.return_value = iter([])
        conn.execute.return_value.fetchone.return_value = {"n": 1}
        with patch("src.load_rental_clean.fence"), patch("src.load_rental_clean.capacity", return_value=100):
            audit = publish(conn, scope, "owner", "run", raw, {"expected_rows": 2}, SAFE_BYTES, initial_backfill=True)
        self.assertEqual(audit["source_rows"], 2)
        self.assertEqual(audit["published_rows"], 1)
        self.assertEqual(audit["excluded_address_rows"], 1)
        query, rows = conn.cursor.return_value.__enter__.return_value.executemany.call_args.args
        self.assertIn("ON CONFLICT(unique_key) DO UPDATE", query)
        self.assertIn("IS DISTINCT FROM", query)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "1")

    def test_resume_uses_durable_json_generation_and_frozen_scope(self):
        scope = asdict(CompareScope(end_exclusive="2027-01-01"))
        plan = {"scope": scope, "source": {"generation": 2}, "expected_rows": 10}
        durable = json.loads(json.dumps({"scope": scope, "plan": plan, "expected_rows": 10, "cursor": ["date", "key"]}))
        self.assertTrue(can_resume(durable, plan))
        self.assertFalse(can_resume(durable, dict(plan, source={"generation": 3})))
        self.assertFalse(can_resume(durable, dict(plan, expected_rows=11)))

    def test_old_status_and_descriptor_changes_detected_without_resolution_timestamp(self):
        original = fixture(created_date="2022-01-01T00:00:00")
        self.assertEqual(source_hash(original), source_hash(copy.deepcopy(original)))
        self.assertNotEqual(source_hash(original), source_hash(dict(original, status="Closed")))
        self.assertNotEqual(source_hash(original), source_hash(dict(original, descriptor="new description")))

    def test_capacity_includes_peak_and_cannot_raise_safe_ceiling(self):
        conn = Mock()
        conn.execute.return_value.fetchone.return_value = {"n": 390_000_000}
        self.assertEqual(capacity(conn, 1_000_000), 390_000_000)
        with self.assertRaises(ValueError):
            capacity(conn, 11_000_000)
        with self.assertRaises(ValueError):
            capacity(conn, 0, 500_000_000)


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = dashboard_helpers()

    def setUp(self):
        self.coverage = [{"status": "complete", "last_success_at": "2026-11-17T15:00:00Z",
                          "quality": {"validation_passed": True}, "coverage_start": "2022-01-01",
                          "coverage_end": "2026-11-17", "scope": {
                              "bbls": ["3049810001"], "complaint_types": ["HEAT/HOT WATER"]}}]

    def test_unknown_address_scope_cannot_show_zero(self):
        covered = self.helpers["compare_coverage"]
        args = (self.coverage, "2026-01-01", "2026-11-17", ["HEAT/HOT WATER"])
        self.assertFalse(covered({"bbl": None}, *args))
        self.assertFalse(covered({"bbl": "1010780049"}, *args))
        self.assertTrue(covered({"bbl": "3049810001"}, *args))

    def test_geographic_coverage_accepts_missing_bbl_but_requires_zip_and_borough(self):
        row = copy.deepcopy(self.coverage[0])
        row["scope"] = {"boroughs": ["QUEENS"], "incident_zips": ["11377"], "complaint_types": ["HEAT/HOT WATER"]}
        covered = self.helpers["compare_coverage"]
        args = ([row], "2026-01-01", "2026-11-17", ["HEAT/HOT WATER"])
        self.assertTrue(covered({"bbl": None, "borough": "QUEENS", "incident_zip": "11377"}, *args))
        self.assertFalse(covered({"borough": "BROOKLYN", "incident_zip": "11377"}, *args))
        self.assertFalse(covered({"borough": "QUEENS", "incident_zip": "11104"}, *args))

    def test_failed_latest_run_never_extends_previous_coverage(self):
        covered = self.helpers["compare_coverage"]
        self.assertFalse(covered({"bbl": "3049810001"}, self.coverage, "2026-01-01", "2026-11-18", ["HEAT/HOT WATER"]))
        self.assertFalse(covered({"bbl": "3049810001"}, self.coverage, "2026-01-01", "2026-11-17", ["PLUMBING"]))

    def test_zero_months_only_when_complete(self):
        frame = pd.DataFrame({"location_key": pd.Series(dtype="str"), "unique_key": pd.Series(dtype="str"),
                              "created_date": pd.Series(dtype="datetime64[ns]")})
        trend = self.helpers["compare_monthly"](frame, {"known": "A", "unknown": "B"}, "2026-01-01", "2026-04-01", {"known": True, "unknown": False})
        self.assertEqual(len(trend), 6)
        self.assertTrue(trend.loc[trend.location_key.eq("known"), "Số yêu cầu"].eq(0).all())
        self.assertTrue(trend.loc[trend.location_key.eq("unknown"), "Số yêu cầu"].isna().all())
        summary = self.helpers["compare_summary"](frame, {"known": "A", "unknown": "B"}, {"known": True})
        self.assertEqual(summary.iloc[0]["Số yêu cầu"], 0)
        self.assertTrue(pd.isna(summary.iloc[1]["Số yêu cầu"]))

    def test_dashboard_has_no_nyc_api_client(self):
        source = (ROOT / "dashboard/app.py").read_text(encoding="utf8")
        tree = ast.parse(source)
        imports = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        imports += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        self.assertFalse(set(imports) & {"requests", "urllib.request", "src.rental_collect", "rental_collect"})
        self.assertNotIn("/resource/erm2-nwe9", source)


class RuntimeDashboardTests(unittest.TestCase):
    def test_all_five_boroughs_dependent_zip_filters_and_uncollected_area(self):
        import os
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        st.cache_data.clear()
        regions = [("MANHATTAN","10001"),("BROOKLYN","10001"),("QUEENS","11377"),("BRONX","10458"),("STATEN ISLAND","10301")]
        records = [fixture(str(100+i), borough=b, incident_zip=z, bbl=None, incident_address="10 TEST STREET")
                   for i,(b,z) in enumerate(regions)]
        records.append(fixture("legacy", borough="QUEENS",incident_zip="99999",created_date="2020-01-01",bbl=None))
        clean, _, _, _ = clean_profile(pd.DataFrame(records))
        coverage = [{"scope_id":"geo-v2-test-"+b, "scope":{"boroughs":[b],"incident_zips":[z],"bbls":[],
                    "complaint_types":["HEAT/HOT WATER","Noise - Residential","UNSANITARY CONDITION","PLUMBING"]},
                    "status":"complete","last_success_at":"2026-11-17T17:00:00Z","backfill_completed_at":"2026-11-17T17:00:00Z",
                    "coverage_start":"2022-01-01","coverage_end":"2026-11-17","expected_rows":1,"actual_rows":1,"address_count":1,
                    "missing_address_rows":0,"min_created_date":"2026-01-02","max_created_date":"2026-01-02",
                    "quality":{"validation_passed":True,"source_rows":1}} for b,z in regions]
        statements = []
        def execute(sql,*args):
            statements.append((sql,args))
            result=MagicMock()
            if "AS coverage" in sql:
                result.fetchone.return_value={"coverage":"coverage","members":"members"}
            elif "information_schema.columns" in sql:
                result.__iter__.return_value=iter({"column_name":c} for c in list(COLUMNS)+["location_key","address_normalized","backfill_completed_at"])
            elif "FROM public.nyc311_rental_coverage" in sql:
                result.fetchall.return_value=coverage
            elif "FROM public.nyc311_rental_sync_runs" in sql:
                result.fetchone.return_value={"status":"complete"}
            elif "FROM public.nyc311_rental_demo" in sql:
                result.fetchall.return_value=clean.to_dict("records")
            return result
        conn=MagicMock();conn.execute.side_effect=execute
        with patch.dict(os.environ,{"DATABASE_URL":"postgresql://fixture.invalid/test"}),patch("psycopg.connect") as connect_mock,\
                patch("requests.Session.get",side_effect=AssertionError("Dashboard called HTTP")):
            connect_mock.return_value.__enter__.return_value=conn
            app=AppTest.from_file(str(ROOT/"dashboard/app.py"),default_timeout=45).run()
            next(x for x in app.button if x.key=="oct11_nav_So sánh địa chỉ").click().run()
            self.assertEqual(len(app.exception),0)
            self.assertEqual(len(next(x for x in app.selectbox if x.key=="compare_borough").options),6)
            self.assertEqual(len(next(x for x in app.multiselect if x.key=="compare_address_labels_v6").options),5)
            for b,z in regions:
                next(x for x in app.selectbox if x.key=="compare_borough").set_value(b).run()
                self.assertEqual(len(app.exception),0)
                self.assertEqual(next(x for x in app.selectbox if x.key=="compare_zip").value,None)
                self.assertEqual(next(x for x in app.multiselect if x.key=="compare_address_labels_v6").value,[])
                next(x for x in app.selectbox if x.key=="compare_zip").set_value(z).run()
                addresses=next(x for x in app.multiselect if x.key=="compare_address_labels_v6")
                self.assertEqual(len(addresses.options),1)
                self.assertEqual(addresses.options, ["10 TEST STREET"])
                addresses.set_value([addresses.options[0]]).run()
                self.assertEqual(len(app.exception),0)
                self.assertEqual(app.dataframe[0].value["Số yêu cầu"].tolist(),[1])
            # A scope that ceases to be valid must not retain its address or show false zero.
            coverage[-1]["status"]="failed"
            app.run()
            self.assertEqual(len(app.exception),0)
            self.assertTrue(any("Chưa có dữ liệu chi tiết được công bố cho Staten Island" in x.value for x in app.info))
            self.assertTrue(next(x for x in app.multiselect if x.key=="compare_address_labels_v6").disabled)
            details=[sql for sql,args in statements if "FROM public.nyc311_rental_demo" in sql]
            self.assertTrue(all("m.unique_key=d.unique_key" in sql and "d.created_date<c.coverage_end" in sql for sql in details))
        st.cache_data.clear()

    def test_compare_selection_examples_empty_filter_and_new_publication(self):
        import os
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        st.cache_data.clear()
        raw = [fixture("1", borough="QUEENS", incident_zip="11377", bbl=None),
               fixture("2", borough="QUEENS", incident_zip="11377", bbl="4012340001", incident_address="62-01 39 AVENUE",
                       complaint_type="UNSANITARY CONDITION"),
               fixture("3", borough="QUEENS", incident_zip="11377", bbl="4012340002", incident_address="63-03 39 AVENUE",
                       complaint_type="Noise - Residential", created_date="2022-01-02T03:04:05.000")]
        clean, audit, _, _ = clean_profile(pd.DataFrame(raw))
        audit["validation_passed"] = True
        coverage = [{"scope_id": "geo-v2-test", "scope": {"boroughs": ["QUEENS"], "incident_zips": ["11377"], "bbls": [],
                     "complaint_types": ["HEAT/HOT WATER", "Noise - Residential", "UNSANITARY CONDITION", "PLUMBING"]},
                     "status": "complete", "last_success_at": "2026-11-17T17:00:00Z", "backfill_completed_at": "2026-11-17T17:00:00Z",
                     "coverage_start": "2022-01-01", "coverage_end": "2026-11-17", "expected_rows": 3, "actual_rows": 3,
                     "address_count": 3, "missing_address_rows": 0, "min_created_date": "2022-01-02", "max_created_date": "2026-01-02", "quality": audit}]

        def execute(sql, *args):
            result = MagicMock()
            if "AS coverage" in sql:
                result.fetchone.return_value = {"coverage": "coverage", "members": "members"}
            elif "information_schema.columns" in sql:
                columns = list(COLUMNS)+["address_normalized", "location_key", "backfill_completed_at"]
                result.__iter__.return_value = iter({"column_name": col} for col in columns)
            elif "FROM public.nyc311_rental_coverage" in sql:
                result.fetchall.return_value = coverage
            elif "FROM public.nyc311_rental_sync_runs" in sql:
                result.fetchone.return_value = {"status": "complete"}
            elif "FROM public.nyc311_rental_demo" in sql:
                result.fetchall.return_value = clean.to_dict("records")
            return result

        conn = MagicMock()
        conn.execute.side_effect = execute
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://fixture.invalid/test"}), \
                patch("psycopg.connect") as connect_mock, \
                patch("requests.Session.get", side_effect=AssertionError("Dashboard called HTTP")):
            connect_mock.return_value.__enter__.return_value = conn
            app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=45).run()
            next(x for x in app.button if x.key == "oct11_nav_So sánh địa chỉ").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.error), 0)
            self.assertEqual(len(next(x for x in app.multiselect if x.key == "compare_address_labels_v6").options), 3)
            self.assertEqual(next(x for x in app.multiselect if x.key == "compare_address_labels_v6").value, [])
            self.assertTrue(all("11377" not in label for label in next(x for x in app.multiselect if x.key == "compare_address_labels_v6").options))
            next(x for x in app.button if x.key == "compare_examples").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(next(x for x in app.multiselect if x.key == "compare_address_labels_v6").value), 2)
            keys = clean.address_normalized.tolist()
            for count in (1, 2, 3):
                next(x for x in app.multiselect if x.key == "compare_address_labels_v6").set_value(keys[:count]).run()
                self.assertEqual(len(app.exception), 0)
                self.assertEqual(len(app.error), 0)
                self.assertEqual(len(app.dataframe[0].value), count)
            self.assertEqual(next(x for x in app.selectbox if x.key == "compare_period").value, "Toàn bộ đã thu thập")
            self.assertEqual(app.dataframe[0].value["Số yêu cầu"].tolist(), [1, 1, 1])
            plots = [json.loads(x.proto.spec) for x in app.get("plotly_chart")]
            self.assertTrue(all(trace.get("orientation") == "h" for trace in plots[0]["data"]))
            next(x for x in app.selectbox if x.key == "compare_period").set_value("365 ngày gần nhất").run()
            self.assertEqual(app.dataframe[0].value["Số yêu cầu"].tolist(), [1, 1, 0])
            self.assertTrue(any("Phản ánh gần nhất được ghi nhận vào 02/01/2022." in x.value for x in app.info))
            next(x for x in app.multiselect if x.key == "compare_types").set_value(["PLUMBING"]).run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.get("plotly_chart")), 0)
            next(x for x in app.selectbox if x.key == "compare_period").set_value("Toàn bộ đã thu thập").run()
            self.assertTrue(any("Chưa thấy phản ánh phù hợp với bộ lọc này" in message.value for message in app.info))
            self.assertEqual({expander.label for expander in app.expander}, {"Nguồn dữ liệu và phương pháp"})
            # The PostgreSQL version poll must invalidate the heavy cached table after publication.
            next(x for x in app.multiselect if x.key == "compare_address_labels_v6").set_value(keys[:1]).run()
            next(x for x in app.multiselect if x.key == "compare_types").set_value(["HEAT/HOT WATER"]).run()
            self.assertEqual(app.dataframe[0].value.iloc[0]["Số yêu cầu"], 1)
            raw.append(fixture("4", borough="QUEENS", incident_zip="11377", bbl=None, created_date="2026-01-03T03:04:05.000"))
            clean, _, _, _ = clean_profile(pd.DataFrame(raw))
            coverage[0]["last_success_at"] = "2026-11-17T17:01:00Z"
            coverage[0]["actual_rows"] = 4
            app.run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(app.dataframe[0].value.iloc[0]["Số yêu cầu"], 2)
        st.cache_data.clear()

    def test_history_has_three_question_pages_and_scoped_filters(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        st.cache_data.clear()
        app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=45).run()
        next(item for item in app.button if item.key == "oct11_nav_Tổng quan").click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual([item.label for item in app.button if item.key and item.key.startswith("oct11_nav_")], ["Tổng quan", "Theo thời gian", "Theo khu vực", "So sánh địa chỉ"])
        for name in ("Tổng quan", "Theo thời gian", "Theo khu vực"):
            next(item for item in app.button if item.key == f"oct11_nav_{name}").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.error), 0)
        next(item for item in app.radio if item.key == "history_geo_metric").set_value("Yêu cầu trên 1.000 dân").run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.get("plotly_chart")), 2)
        next(item for item in app.radio if item.key == "history_area").set_value("Địa bàn cộng đồng").run()
        self.assertEqual(len(app.exception), 0)
        next(item for item in app.button if item.key == "oct11_nav_Tổng quan").click().run()
        next(item for item in app.multiselect if item.key == "history_years").set_value([2025]).run()
        self.assertEqual(len(app.exception), 0)
        cards = [item.value for item in app.markdown if 'story-metric-value' in item.value]
        self.assertTrue(any('3,655,041' in card for card in cards))
        next(item for item in app.selectbox if item.key == "history_complaint").set_value("HEAT/HOT WATER").run()
        self.assertEqual(len(app.exception), 0)
        expected = pd.read_parquet(ROOT / "outputs/tables/dashboard_request_cube.parquet")
        expected = int(expected.loc[expected.year.eq(2025) & expected.complaint_type.eq("HEAT/HOT WATER"), "requests"].sum())
        cards = [item.value for item in app.markdown if 'story-metric-value' in item.value]
        self.assertTrue(any(f'{expected:,}' in card for card in cards))
        next(item for item in app.multiselect if item.key == "history_years").set_value([]).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("Chọn ít nhất một năm" in item.value for item in app.info))
        st.cache_data.clear()

    def test_postgres_failure_is_not_a_zero_result(self):
        import os
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        st.cache_data.clear()
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://fixture.invalid/test"}), \
                patch("psycopg.connect", side_effect=RuntimeError("connection unavailable")):
            app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=45).run()
            next(x for x in app.button if x.key == "oct11_nav_So sánh địa chỉ").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.error), 1)
            self.assertIn("Chưa đọc được dữ liệu đã xác nhận", app.error[0].value)
            self.assertEqual(len(app.get("plotly_chart")), 0)
            self.assertEqual(len(app.dataframe), 0)
        st.cache_data.clear()


class FinalAnalyticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = dashboard_helpers()

    def test_geographic_publication_rejects_legacy_incomplete_and_malformed_scopes(self):
        valid={"scope_id":"geo-v2-test", "status":"complete", "last_success_at":"2026-11-17T17:00:00Z",
               "backfill_completed_at":"2026-11-17T17:00:00Z", "coverage_start":"2022-01-01","coverage_end":"2026-11-17",
               "quality":{"validation_passed":True}, "scope":{"boroughs":["MANHATTAN"],"incident_zips":["10001"],
                   "complaint_types":["HEAT/HOT WATER"],"bbls":[]}}
        validate=self.helpers["compare_geo_published"]
        self.assertTrue(validate(valid))
        invalid=[dict(valid,status="running"),dict(valid,backfill_completed_at=None),dict(valid,quality={}),dict(valid,scope_id="legacy")]
        for field,value in [("boroughs",[]),("boroughs",["UNKNOWN"]),("incident_zips",[]),("incident_zips",["1000"]),("bbls",["1012340001"])]:
            item=copy.deepcopy(valid);item["scope"][field]=value;invalid.append(item)
        self.assertTrue(all(not validate(item) for item in invalid))

    def test_same_zip_in_different_boroughs_never_broadens_geography(self):
        frame=pd.DataFrame({"borough":["MANHATTAN","BROOKLYN","QUEENS"],"incident_zip":["10001","10001","11377"],"unique_key":["A","B","C"]})
        result=self.helpers["compare_geography"](frame,"MANHATTAN","10001")
        self.assertEqual(result.unique_key.tolist(),["A"])
        self.assertTrue(self.helpers["compare_geography"](frame,"BRONX").empty)

    def test_closure_kpis_use_exact_quantiles_and_add_counts_only(self):
        cache=pd.DataFrame({"year_filter":["2022","2023","All years"],"borough_filter":["All boroughs"]*3,
                            "complaint_filter":["All complaint types"]*3,"valid_requests":[2,8,15],"median":[1,100,7]})
        stats=self.helpers["historical_closure_stats"](cache,[2022,2023],None,None,20)
        self.assertEqual(stats["valid"],10)
        self.assertEqual(stats["rate"],50)
        self.assertIsNone(stats["median"])
        all_years=self.helpers["historical_closure_stats"](cache,[2022,2023,2024,2025],None,None,30)
        self.assertEqual(all_years["median"],7)
        with self.assertRaises(ValueError):
            self.helpers["historical_closure_stats"](cache,[2022],None,None,1)

    def test_many_requests_same_day_and_single_month(self):
        frame = pd.DataFrame({"location_key": ["A"]*3, "unique_key": ["1", "2", "3"],
                              "complaint_type": ["HEAT/HOT WATER"]*3,
                              "created_date": pd.to_datetime(["2026-01-02 01:00", "2026-01-02 20:00", "2026-01-03 01:00"])})
        summary = self.helpers["compare_summary"](frame, {"A": "A"}, {"A": True}).iloc[0]
        self.assertEqual(summary["Số yêu cầu"], 3)
        self.assertEqual(summary["Số ngày có phản ánh"], 2)
        self.assertEqual(summary["Số tháng có phản ánh"], 1)
        findings = self.helpers["compare_findings"](frame.iloc[:2], {"A": "A"}, ["HEAT/HOT WATER"])
        self.assertFalse(findings["A"][0]["repeated_days"])

    def test_365_day_lower_boundary_and_exclusive_upper_boundary(self):
        end = pd.Timestamp("2026-11-17 12:00")
        start = end-pd.Timedelta(days=365)
        dates = pd.Series([start-pd.Timedelta(seconds=1), start, end-pd.Timedelta(seconds=1), end])
        self.assertEqual((dates.ge(start) & dates.lt(end)).tolist(), [False, True, True, False])

    def test_address_colors_remain_consistent_and_distinct(self):
        first = self.helpers["compare_colors"](["A", "B", "C"])
        second = self.helpers["compare_colors"](["C", "B"], first)
        self.assertEqual(second["B"], first["B"])
        self.assertEqual(second["C"], first["C"])
        self.assertEqual(len(set(first.values())), 3)
        inserted = self.helpers["compare_colors"](["new", "B"], first)
        self.assertEqual(inserted["B"], first["B"])
        self.assertNotEqual(inserted["new"], first["B"])

    def test_quarters_preserve_counts_filters_and_unknown_periods(self):
        frame = pd.DataFrame({"unique_key": list("123456"), "location_key": ["A"]*5+["B"],
                              "created_date": pd.to_datetime(["2023-12-31", "2024-01-01", "2024-03-31", "2024-04-01", "2024-07-01", "2024-02-01"])})
        args = (frame, {"A":"Address A", "unknown":"Unknown"}, "2024-01-01", "2024-07-01", {"A":True})
        quarter = self.helpers["compare_timeline"](*args, freq="Q")
        monthly = self.helpers["compare_timeline"](*args, freq="M")
        self.assertEqual(quarter.loc[quarter.location_key.eq("A"), "Số yêu cầu"].tolist(), [2, 1])
        self.assertEqual(monthly["Số yêu cầu"].sum(), quarter["Số yêu cầu"].sum())
        self.assertEqual(quarter["Số yêu cầu"].sum(), 3)
        self.assertTrue(quarter.loc[quarter.location_key.eq("unknown"), "Số yêu cầu"].isna().all())

    def test_sparse_calendar_threshold_uses_distinct_in_scope_months(self):
        for end, active, expected in [("2025-01-01", 8, "Q"), ("2025-01-01", 9, "M"), ("2024-01-01", 1, "M")]:
            with self.subTest(end=end, active=active):
                dates = list(pd.date_range("2022-01-01", periods=active, freq="MS"))+[pd.Timestamp("2022-01-01")]*100+[pd.Timestamp(end)]
                frame = pd.DataFrame({"created_date":dates})
                self.assertEqual(self.helpers["compare_default_frequency"](frame,"2022-01-01",end), expected)

    def test_empty_recent_window_uses_only_that_addresss_last_record(self):
        history = pd.DataFrame({"location_key":["A","A","B"], "created_date":pd.to_datetime(["2022-01-02","2026-01-01","2025-12-30"])})
        message = self.helpers["compare_empty_message"](history,"A","2026-01-01","365 ngày gần nhất",True)
        self.assertEqual(message,"Không ghi nhận phản ánh phù hợp trong 365 ngày gần nhất. Phản ánh gần nhất được ghi nhận vào 02/01/2022.")
        unknown = self.helpers["compare_empty_message"](history,"A","2026-01-01","365 ngày gần nhất",False)
        self.assertIn("Chưa có đủ dữ liệu",unknown)

    def test_signed_contributions_reconcile_when_groups_appear_or_disappear(self):
        frame = pd.DataFrame({"year":[2022,2022,2025,2022,2025,2023], "complaint_type":["A","A","A","B","C","A"],
                              "requests":[10,5,30,20,7,999]})
        result = self.helpers["historical_contribution"](frame,[2022,2023,2025]).set_index("complaint_type")
        self.assertEqual(result.delta.to_dict(),{"A":15,"B":-20,"C":7})
        self.assertEqual(result.delta.sum(),2)
        for start, end in [(10,10),(20,10),(0,10)]:
            with self.subTest(start=start,end=end):
                data = pd.DataFrame({"year":[2022,2025],"complaint_type":["A","B"],"requests":[start,end]})
                self.assertEqual(self.helpers["historical_contribution"](data,[2022,2025]).delta.sum(),end-start)

    def test_seasonal_profile_uses_same_years_zero_months_and_leap_days(self):
        frame = pd.DataFrame({"year":[2023,2024,2024],"month":[2,2,3],"requests":[28,58,31]})
        profile = self.helpers["historical_seasonality"](frame,[2023,2024]).set_index("month")
        self.assertEqual(len(profile),12)
        self.assertEqual(profile.loc[2,"mean_requests"],43)
        self.assertEqual(profile.loc[2,"mean_daily"],1.5)
        self.assertEqual(profile.loc[3,"mean_requests"],15.5)
        self.assertEqual(profile.loc[2,"peak_years"],2)
        self.assertEqual(profile.loc[1,"mean_requests"],0)

    def test_seasonal_contrast_weights_calendar_days_and_excludes_other_years(self):
        frame = pd.DataFrame({"year":[2023,2024,2024,2025], "month":[2,2,6,2], "requests":[90,182,92,99999]})
        result = self.helpers["historical_seasonal_contrast"](frame,[2023,2024]).set_index("year")
        self.assertEqual(result.loc[2023,"winter_daily"],1)
        self.assertEqual(result.loc[2024,"winter_daily"],2)
        self.assertEqual(result.loc[2024,"summer_daily"],1)
        self.assertNotIn(2025,result.index)

    def test_composition_keeps_other_groups_and_correct_denominator(self):
        frame = pd.DataFrame([{"year": year, "complaint_type": str(kind), "requests": kind+1}
                              for year in [2022, 2025] for kind in range(8)])
        mix = self.helpers["historical_mix"](frame, [2022, 2025], top_n=3)
        self.assertIn("Nhóm khác", mix.group.tolist())
        self.assertTrue(mix.groupby("year").share.sum().eq(100).all())
        self.assertEqual(mix.groupby("year").requests.sum().tolist(), frame.groupby("year").requests.sum().tolist())

    def test_unselected_historical_year_is_unknown_not_zero(self):
        frame = pd.DataFrame({"year": [2022, 2024], "month": [1, 1], "requests": [10, 20]})
        monthly = self.helpers["historical_monthly"](frame, [2022, 2024])
        self.assertTrue(monthly.loc[monthly.year.eq(2023), "requests"].isna().all())
        self.assertEqual(monthly.loc[monthly.year.eq(2022), "requests"].sum(), 10)

    def test_population_denominators_are_not_averaged_or_guessed(self):
        frame = pd.DataFrame({"borough": ["A", "B", "UNKNOWN"], "requests": [100, 100, 200]})
        population = pd.DataFrame({"borough": ["A", "B"], "population_2020": [1000, 2000]})
        result = self.helpers["historical_area_table"](frame, population).set_index("borough")
        self.assertEqual(result.loc["A", "per_1000"], 100)
        self.assertEqual(result.loc["B", "per_1000"], 50)
        self.assertTrue(pd.isna(result.loc["UNKNOWN", "per_1000"]))
        self.assertEqual(result.requests.sum(), 400)

    def test_local_backfill_matches_saved_quality_when_available(self):
        paths = list((ROOT / "data/rental/runs").glob("*/quality.json"))
        if not paths:
            self.skipTest("No local backfill artifact; this test never queries NYC or PostgreSQL")
        for path in paths:
            raw_path = path.parent / "raw.parquet"
            if not raw_path.exists():
                continue
            saved = json.loads(path.read_text(encoding="utf8"))
            df, audit, _, _ = clean_profile(pd.read_parquet(raw_path))
            self.assertEqual(audit["source_rows"], saved["source_rows"])
            self.assertEqual(int(df.has_valid_address.sum()), saved["published_rows"])
            self.assertEqual(df.location_key.nunique(), saved["published_address_count"])
            self.assertEqual(audit["bbl_with_multiple_addresses"], saved["bbl_with_multiple_addresses"])


if __name__ == "__main__":
    unittest.main()
