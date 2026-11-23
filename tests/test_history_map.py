"""Community District map acceptance checks against the saved citywide history."""
import ast
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
import plotly.express as px


ROOT = Path(__file__).resolve().parents[1]


class HistoricalMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boards = pd.read_parquet(ROOT / "outputs/tables/dashboard_board_cube.parquet")
        cls.population = pd.read_csv(ROOT / "data/external/community_district_population_2020.csv")
        cls.geojson = json.loads((ROOT / "data/external/nyc_community_districts.geojson").read_text(encoding="utf8"))
        tree = ast.parse((ROOT / "dashboard/app.py").read_text(encoding="utf8"))
        names = {"historical_filter", "historical_area_table", "historical_district_map_data",
                 "historical_district_map_figure"}
        nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
        nodes += [node for node in tree.body if isinstance(node, ast.Assign)
                  and any(isinstance(target, ast.Name) and target.id in {"MAP_VIEWS", "TEXT"}
                          for target in node.targets)]
        cls.helpers = {"pd": pd, "px": px}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), "history_map_helpers", "exec"), cls.helpers)

    def map_data(self, years, borough=None, complaint=None, geojson=None, population=None):
        population = self.population if population is None else population
        frame = self.helpers["historical_filter"](self.boards, years, borough, complaint)
        areas = self.helpers["historical_area_table"](frame, population, district=True)
        return self.helpers["historical_district_map_data"](
            areas, population, self.geojson if geojson is None else geojson, borough)

    def reference_counts(self, years, borough=None, complaint=None):
        # Independent join: construct each official label from the saved Census table.
        population = self.population.copy()
        if borough:
            population = population.loc[population.borough.eq(borough)].copy()
        population["community_board"] = (population.community_district.astype(str).str.zfill(2)
                                          + " " + population.borough)
        frame = self.boards.loc[self.boards.year.isin(years)]
        if borough:
            frame = frame.loc[frame.borough.eq(borough)]
        if complaint:
            frame = frame.loc[frame.complaint_type.eq(complaint)]
        matched = population.merge(frame, on=["borough", "community_board"], how="left")
        return matched.groupby("boro_cd").requests.sum().astype("int64").sort_index()

    def test_citywide_counts_and_boundaries_use_all_59_districts(self):
        original = copy.deepcopy(self.geojson)
        districts, boundaries, key = self.map_data([2022, 2023, 2024, 2025])
        self.assertEqual(len(districts), 59)
        self.assertEqual(len(boundaries["features"]), 59)
        self.assertEqual(int(self.boards.requests.sum()), 13_506_494)
        self.assertEqual(int(districts.requests.sum()), 13_245_399)
        self.assertEqual(int(self.boards.requests.sum() - districts.requests.sum()), 261_095)
        pd.testing.assert_series_equal(districts.set_index("boro_cd").requests.sort_index(),
                                       self.reference_counts([2022, 2023, 2024, 2025]))
        self.assertEqual(set(districts.boro_cd_str),
                         {feature["properties"][key] for feature in boundaries["features"]})
        self.assertEqual(self.geojson, original)

    def test_year_borough_and_complaint_filters_match_independent_city_history(self):
        for years in ([2022], [2025], [2022, 2024]):
            for borough, size in ((None, 59), ("MANHATTAN", 12), ("BRONX", 12),
                                  ("BROOKLYN", 18), ("QUEENS", 14), ("STATEN ISLAND", 3)):
                for complaint in (None, "HEAT/HOT WATER", "Noise - Residential"):
                    with self.subTest(years=years, borough=borough, complaint=complaint):
                        districts, boundaries, _ = self.map_data(years, borough, complaint)
                        self.assertEqual(len(districts), size)
                        self.assertEqual(len(boundaries["features"]), size)
                        pd.testing.assert_series_equal(districts.set_index("boro_cd").requests.sort_index(),
                                                       self.reference_counts(years, borough, complaint))
                        np.testing.assert_allclose(districts.per_1000,
                                                   districts.requests / districts.population_2020 * 1000)

    def test_multi_year_rate_is_cumulative_with_fixed_population(self):
        first, _, _ = self.map_data([2022], "BRONX", "HEAT/HOT WATER")
        last, _, _ = self.map_data([2025], "BRONX", "HEAT/HOT WATER")
        combined, _, _ = self.map_data([2022, 2025], "BRONX", "HEAT/HOT WATER")
        np.testing.assert_array_equal(combined.requests, first.requests + last.requests)
        np.testing.assert_allclose(combined.per_1000, first.per_1000 + last.per_1000)
        lead = self.map_data([2022, 2023, 2024, 2025])[0].set_index("boro_cd").loc[105]
        self.assertEqual(int(lead.requests), 217_001)
        self.assertAlmostEqual(lead.per_1000, 217_001 / 63_600 * 1000)

    def test_rare_complaint_has_zero_districts_and_preserves_small_nonzero_rate(self):
        year, complaint = (int(self.boards.loc[self.boards.complaint_type.eq("ASBESTOS"), "year"].iloc[0]), "ASBESTOS")
        districts, geojson, key = self.map_data([year], complaint=complaint)
        self.assertEqual(len(districts), 59)
        self.assertEqual(districts.requests.sum(), 1)
        self.assertEqual(districts.requests.eq(0).sum(), 58)
        self.assertGreater(districts.per_1000.max(), 0)
        self.assertLess(districts.per_1000.max(), .05)
        fig = self.helpers["historical_district_map_figure"](districts, geojson, key, use_rate=True)
        self.assertIn(".4~g", fig.data[0].hovertemplate)
        self.assertEqual(fig.layout.coloraxis.colorbar.tickformat, ",.4~g")
        self.assertEqual(fig.layout.coloraxis.cmax, districts.per_1000.max())

    def test_geojson_identifier_variants_reuse_geometry_without_mutating_source(self):
        for key in ("BoroCD", "borocd", "BORO_CD"):
            with self.subTest(key=key):
                source = copy.deepcopy(self.geojson)
                for feature in source["features"]:
                    feature["properties"][key] = float(feature["properties"].pop("boro_cd"))
                original = copy.deepcopy(source)
                districts, geojson, actual_key = self.map_data([2025], "QUEENS", geojson=source)
                self.assertEqual(actual_key, key)
                self.assertEqual(len(geojson["features"]), 14)
                self.assertEqual(source, original)
                self.assertEqual(set(districts.boro_cd_str),
                                 {feature["properties"][key] for feature in geojson["features"]})

    def test_missing_assets_and_invalid_population_are_not_converted_to_zero(self):
        for source in ({}, {"features": []}, {"features": [{"properties": {"wrong_key": 101}}]}):
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.map_data([2025], geojson=source)
        for bad_value in (0, -1, np.nan):
            population = self.population.copy()
            population.loc[0, "population_2020"] = bad_value
            with self.subTest(population=bad_value), self.assertRaises(ValueError):
                self.map_data([2025], population=population)
        missing_boundary = copy.deepcopy(self.geojson)
        missing_boundary["features"] = [feature for feature in missing_boundary["features"]
                                         if feature["properties"]["boro_cd"] != "101"]
        with self.assertRaises(ValueError):
            self.map_data([2025], geojson=missing_boundary)

    def test_streamlit_map_tracks_live_filters_and_metric_without_address_queries(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        st.cache_data.clear()
        app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=45)
        app.session_state["app_mode"] = "Khám phá lịch sử NYC 311"
        app.session_state["history_view"] = "Theo khu vực"
        with patch("psycopg.connect", side_effect=AssertionError("History must not read address data")):
            app.run()
            for borough, size in ((None, 59), ("MANHATTAN", 12), ("BRONX", 12),
                                  ("BROOKLYN", 18), ("QUEENS", 14), ("STATEN ISLAND", 3)):
                next(item for item in app.selectbox if item.key == "history_borough").set_value(borough)
                next(item for item in app.multiselect if item.key == "history_years").set_value([2025])
                app.run()
                next(item for item in app.selectbox if item.key == "history_complaint").set_value("HEAT/HOT WATER").run()
                for metric in ("Tổng số yêu cầu", "Yêu cầu trên 1.000 dân"):
                    next(item for item in app.radio if item.key == "history_geo_metric").set_value(metric).run()
                    self.assertEqual(len(app.exception), 0)
                    self.assertEqual(len(app.error), 0)
                    charts = [json.loads(item.proto.spec) for item in app.get("plotly_chart")]
                    self.assertEqual(len(charts), 2)
                    trace = charts[1]["data"][0]
                    self.assertEqual(trace["type"], "choroplethmap")
                    self.assertEqual(len(trace["locations"]), size)
                    expected = self.map_data([2025], borough, "HEAT/HOT WATER")[0]
                    expected = expected.set_index("boro_cd_str").loc[trace["locations"]]
                    # Plotly serializes NumPy arrays as binary; customdata retains the exact values too.
                    import base64
                    z = trace["z"]
                    actual = np.frombuffer(base64.b64decode(z["bdata"]), dtype=z["dtype"]) if isinstance(z, dict) else z
                    np.testing.assert_allclose(actual, expected.per_1000 if metric.startswith("Yêu cầu") else expected.requests)
                    self.assertGreaterEqual(charts[1]["layout"]["coloraxis"]["colorbar"]["tickfont"]["size"], 14)
            next(item for item in app.radio if item.key == "history_area").set_value("Địa bàn cộng đồng").run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.get("plotly_chart")), 2)
            next(item for item in app.multiselect if item.key == "history_years").set_value([]).run()
            self.assertEqual(len(app.get("plotly_chart")), 0)
            self.assertTrue(any("Chọn ít nhất một năm" in item.value for item in app.info))
        st.cache_data.clear()

    def test_streamlit_unmapped_requests_and_missing_boundaries_keep_borough_bar(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        st.cache_data.clear()
        app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=45)
        for key, value in {"app_mode": "Khám phá lịch sử NYC 311", "history_view": "Theo khu vực",
                           "history_years": [2022], "history_borough": "BRONX",
                           "history_complaint": "Bridge Condition"}.items():
            app.session_state[key] = value
        app.run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.get("plotly_chart")), 1)
        self.assertTrue(any("Không có yêu cầu đối chiếu được địa bàn cộng đồng" in item.value for item in app.info))
        self.assertTrue(any("13 yêu cầu" in item.value for item in app.markdown))

        exists = Path.exists
        with patch.object(Path, "exists", lambda path: False if path.name == "nyc_community_districts.geojson" else exists(path)):
            next(item for item in app.selectbox if item.key == "history_complaint").set_value(None).run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.get("plotly_chart")), 1)
            self.assertTrue(any("Chưa đọc được ranh giới" in item.value for item in app.warning))
        st.cache_data.clear()


if __name__ == "__main__":
    unittest.main()
