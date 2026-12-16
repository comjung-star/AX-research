import unittest
from study import *


class Tests(unittest.TestCase):
    def test_integrity(self):
        mf = read(D / "input_manifest.json")
        check(R, mf["files"])
        self.assertEqual(fingerprints(data()[-1]), mf["text_sha256"])
        with self.assertRaises(AssertionError):
            check(R, {"config/embedding_model.json": "0" * 64})

    def test_dimension_norm(self):
        valid(np.eye(2), 2, 2)
        for v in [np.eye(3), np.zeros((2, 2)), np.full((2, 2), np.nan)]:
            with self.assertRaises(AssertionError):
                valid(v, 2, 2)

    def test_cosine(self):
        a, b = np.eye(2)
        self.assertEqual([cosine(a, v) for v in (a, b, -a)], [1, 0, -1])

    def test_ptc(self):
        a, b = np.eye(2)
        self.assertAlmostEqual(
            ptc(dict(x=a, y=b), "x", dict(zip(fields, "xyx"))), 2 / 3
        )

    def test_order(self):
        self.assertEqual(order(dict(b=1, a=1, c=2)), ["c", "a", "b"])

    def test_duplicate(self):
        self.assertEqual(fill_from_base([1, 1, 2], [1, 2, 3], 3), [1, 2, 3])

    def test_preservation(self):
        ds = data()
        zero = {t: np.zeros(2) for t in ds[-1].values()}
        r = rank(zero, ds)
        control({m: r for m in models})
        self.assertTrue(any(a["main_cases"] for a in r.values()))
        self.assertTrue(any(a["additional_cases"] for a in r.values()))

    def test_matched(self):
        def case(n):
            return {
                "q": dict(
                    base_order=list(range(10)),
                    main_cases=[4],
                    additional_cases=[5],
                    unique_budget=n,
                    sets={k: list(range(n)) for k in keys},
                )
            }

        x, _ = control(dict(BGE=case(6), MiniLM=case(8)))
        self.assertEqual(x["BGE"], x["MiniLM"])

    def test_metrics(self):
        self.assertEqual(metric([1, 2], {2, 3, 4}), (0.5, 1 / 3, 0.4))
        self.assertEqual(metric([1], set()), (0, 0, 0))

    def test_stats(self):
        self.assertEqual(stats([1.0] * 20)["ci95_individual_pp"], [100, 100])
        self.assertEqual(signs([1.0] * 20), 2 / 2**20)
        self.assertEqual(signs([0] * 20), 1)
        np.testing.assert_allclose(
            holm([0.04, 0.01, 0.03, 0.2]), [0.09, 0.04, 0.09, 0.2]
        )
