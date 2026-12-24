import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from src import pipeline as p


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = p.load_data()
        with redirect_stdout(StringIO()):
            cls.df = p.transform_data(p.clean_data(cls.raw))

    def test_counts_and_prices(self):
        p.validate(self.df)
        self.assertEqual(self.raw.shape, (205, 30))
        self.assertEqual(self.df.shape, (198, 40))
        self.assertEqual(self.df.price.tolist(), self.raw.drop_duplicates().price.dropna().tolist())

    def test_date_formats(self):
        dates = self.df.transaction_date
        self.assertEqual(dates.iloc[:4].dt.day.tolist(), [1, 2, 3, 4])
        inferred = dates[self.df.date_inferred == 1].dt.strftime("%Y-%m-%d")
        self.assertEqual(inferred.tolist(), ["2025-02-10", "2025-05-21"])
        self.assertTrue(dates.is_unique)

    def test_missing_values(self):
        df = self.df
        self.assertEqual(df.loc[df.horsepower_imputed == 1, "horsepower"].tolist(), [73, 116, 73])
        self.assertEqual(df.stroke_not_applicable.sum(), 4)
        self.assertTrue(df.stroke.eq(0).equals(df["engine-type"].eq("rotor")))
        self.assertEqual(df.make.eq("unknown").sum(), 1)

    def test_features(self):
        for col in ("curb-weight_minmax", "horsepower_minmax"):
            self.assertEqual((self.df[col].min(), self.df[col].max()), (0, 1))
        self.assertTrue(p.minmax(pd.Series([4, 4])).eq(0).all())
        for style in self.df["body-style"].unique():
            self.assertTrue(self.df["body_" + style].eq(self.df["body-style"].eq(style)).all())

    def test_export(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            output = Path(tmp) / "processed.csv"
            p.save_data(self.df, output)
            pd.testing.assert_frame_equal(pd.read_csv(output, parse_dates=[p.DATE]), self.df)
            with self.assertRaises(ValueError):
                p.save_data(self.df, p.RAW)
