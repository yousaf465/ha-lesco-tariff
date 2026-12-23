import runpy
import unittest
from pathlib import Path

parser = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                            "custom_components/lesco_tariff/schedule_parse.py"))


class LoadScheduleTests(unittest.TestCase):
    def test_areas(self):
        select = parser["selections"]
        self.assertEqual(select([]), [])
        self.assertEqual(select(["Model Town", "MODEL TOWN", "Block Z | West", "|30305"]),
                         [("Model Town", ""), ("Block Z", "West"), ("", "30305")])
        for value in [" | ", "A|B|C", "---"]:
            with self.assertRaises(ValueError):
                select([value])

    def test_lookup(self):
        links, table = parser["read_source"](b"""
        <a href="/data/current.pdf">Load Management Schedule</a>
        <a href="/work.pdf">Shutdown Schedule</a>
        <a href="https://lesco.gov.pk.invalid/">Load shedding</a>
        <tr><td>Model Town</td><td>30305</td><td>0900-1000, 23:30 to 00:30</td></tr>
        <tr><td>Model Town 30306 NIL</td></tr>""")
        self.assertEqual(list(links), ["https://www.lesco.gov.pk/data/current.pdf"])
        rows = [("url", "test", *row) for row in table]
        match = parser["match"]
        self.assertEqual(len(match(rows, "model town")), 2)
        self.assertEqual(match(rows, "", "30305")[0]["schedule"], "09:00–10:00, 23:30–00:30")
        self.assertEqual(match(rows, "Model Town", "30306")[0]["schedule"], "NIL")
        self.assertFalse(match(rows, "Model Town", "3030"))
        self.assertFalse(match(rows, "DHA"))
