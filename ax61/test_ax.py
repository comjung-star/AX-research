import unittest, tempfile, os, contextlib, itertools
from pathlib import Path
import numpy as np
import data as d, models as m, curves as c, evaluation as e
from run import timed

PAPER = Path("paper").resolve()


class Frozen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t, cls.v = d.external()
        cls.part = e.inputs(PAPER)
        cls.cases = {r["case_id"] for r in cls.part}

    def test_counts(self):
        self.assertEqual((len(self.t), len(self.v), len(self.part)), (602, 102, 2240))

    def test_grade_grid(self):
        self.assertEqual(
            sum(
                len(g)
                for by in e.grades(PAPER, self.cases).values()
                for g in by.values()
            ),
            8960,
        )

    def test_sets(self):
        for by in e.original(PAPER, self.cases).values():
            self.assertEqual({q: len(v) for q, v in by.items()}, e.U)

    def test_config(self):
        self.assertEqual(d.ML["C_grid"], [0.001, 0.01, 0.1, 1])
        self.assertEqual(d.F["learning_rate_grid"], [5e-6, 1e-5, 2e-5])
        self.assertEqual(d.F["seeds"], [42, 43, 44])

    def test_tamper(self):
        self.assertRaises(ValueError, d.checked, d.CONFIG, "bad")

    def test_count_error(self):
        self.assertRaises(ValueError, d.validate, self.t[:-1], 602)

    def test_overlap(self):
        self.assertRaises(ValueError, d.separate, self.t, self.t, set())

    def test_exclusion(self):
        self.assertRaises(
            ValueError, d.separate, self.t, self.v, {self.t[0]["case_id"]}
        )

    def test_ratio(self):
        self.assertRaises(ValueError, d.validate, [self.t[0]] * 2, 2)

    def test_nested(self):
        for seed in d.LC["seeds"]:
            prev = set()
            for f in d.LC["fractions"]:
                idx = set(c.subset(self.t, seed, f))
                self.assertTrue(prev < idx)
                self.assertEqual(
                    len({self.t[i]["query_id"] for i in idx}) * 2, len(idx)
                )
                prev = idx
            self.assertEqual(len(prev), 602)

    def test_paper_roundtrip(self):
        with tempfile.TemporaryDirectory() as t, contextlib.chdir(t):
            e.analyze(PAPER, e.original(PAPER, self.cases), e.grades(PAPER, self.cases))
            self.assertEqual(len(d.rows((d.OUT / "summary.csv").read_text())), 48)


class Synthetic(unittest.TestCase):
    def test_nfc(self):
        self.assertEqual(d.norm(" e\u0301\r\n한\r"), " é\n한\n")

    @staticmethod
    def tok(*s, **kw):
        return dict(input_ids=range(sum(map(len, s)) + 2 * len(s)))

    def test_prefix(self):
        self.assertEqual(len(d.prefix("한글", "가" * 700, self.tok, self.tok)), 506)

    def test_overflow(self):
        self.assertRaises(ValueError, d.prefix, "x" * 511, "", self.tok, self.tok)

    def test_feature(self):
        x = np.eye(2, 1024)
        z = m.features(x, x[::-1])
        self.assertEqual(z.shape, (2, 2049))
        self.assertEqual(z[0].sum(), 2)
        self.assertEqual(m.features(x, x)[0, 0], 1)

    def test_lr_mock(self):
        model = m.fit_lr(
            np.array([[0], [2]]), [dict(weak_label=i) for i in (0, 1)], 0.1
        )
        self.assertEqual(model[0].mean_[0], 1)
        self.assertGreater(model.decision_function([[2]])[0], 0)

    def test_pair_tie(self):
        self.assertEqual(
            c.metrics([dict(query_id="x", weak_label=i) for i in (0, 1)], [1, 1])[
                "acc"
            ],
            0.5,
        )

    def test_choice(self):
        self.assertEqual(c.choose({(2, 1): [1], (1, 2): [1], (1, 1): [1]}), (1, 1))

    def test_diagnostic(self):
        self.assertTrue(c.diagnose({1: [0.5] * 3, 0.75: [0.5] * 3})["flag"])
        self.assertFalse(c.diagnose({1: [0.8] * 3, 0.75: [0.75] * 3})["flag"])

    def test_sort(self):
        self.assertEqual(e.top({"b": 1, "a": 1, "c": 2}, "abc", 2), ["c", "a"])

    def test_nan(self):
        self.assertRaises(ValueError, e.top, {"b": np.nan}, "b", 1)

    def test_missing(self):
        self.assertRaises(ValueError, e.top, {"b": 1}, "ab", 1)

    def test_metrics(self):
        r = e.metric(["a", "b"], dict(a=2, b=1, c=3, d=2), True)
        self.assertEqual((r["precision"], r["recall"], r["f1"]), (0.5, 1 / 3, 0.4))
        self.assertTrue(0 < r["ndcg"] < 1)

    def test_zero(self):
        for k in ("precision", "recall", "f1", "ndcg"):
            self.assertEqual(e.metric(["a"], dict(a=0), True)[k], 0)

    def test_union(self):
        self.assertIsNone(e.metric(["a"], dict(a=3), False)["ndcg"])

    def test_signs(self):
        self.assertEqual(e.signflip([1, 1, 1]), 0.25)

    def test_bootstrap(self):
        self.assertEqual(e.paired([1] * 20)["ci"], [1, 1])

    def test_holm(self):
        self.assertEqual(e.holm([0.04, 0.01]), [0.04, 0.02])

    def test_failed_log(self):
        with tempfile.TemporaryDirectory() as t, contextlib.chdir(t):
            with self.assertRaises(ValueError), timed("mock", "cpu"):
                raise ValueError()
            self.assertFalse(d.read(d.OUT / "execution_log.json")[0]["success"])

    def test_mock_grid(self):
        part = [dict(query_id=q, case_id=str(k)) for q in e.U for k in range(112)]
        with tempfile.TemporaryDirectory() as t, contextlib.chdir(t):
            scores = {m: np.arange(2240) for m in [e.LR, e.ZERO, *e.SEEDS]}
            result = e.recommend(part, scores)
            self.assertEqual(len(d.rows((d.OUT / "scores.csv").read_text())), 11200)
            for by in result.values():
                self.assertEqual(sum(map(len, by.values())), 254)
            e.recommend(part, {e.ZERO: scores[e.ZERO]}, "zero")
            self.assertTrue((d.OUT / "zero_scores.csv").exists())

    def test_duplicate_mock(self):
        part = [dict(query_id=q, case_id=str(k)) for q in e.U for k in range(112)]
        part[1] = part[0]
        self.assertRaises(
            ValueError, e.recommend, part, {e.ZERO: np.zeros(2240)}, "zero"
        )

    def test_guard(self):
        from unittest.mock import patch
        from argparse import Namespace
        import run

        with tempfile.TemporaryDirectory() as t, contextlib.chdir(t), patch.object(
            run, "assets", return_value=(None, None)
        ), patch.object(e, "inputs") as call:
            self.assertRaises(
                FileNotFoundError,
                run.execute,
                Namespace(stage="evaluate", device="cpu", paper=PAPER),
            )
            call.assert_not_called()
