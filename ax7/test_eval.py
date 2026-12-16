from compare import *
import unittest, math, sys, platform


class Checks(unittest.TestCase):
    def test_input(self):
        verify()
        prepare()
        verify()
        self.assertEqual(len(rows("frozen_recommendations.csv")), 762)

    def test_normalization(self):
        self.assertEqual(lower("  한\n ABC\t가 "), "한 abc 가")

    def test_tfidf(self):
        # abc: ab, bc, abc. abd: ab, bd, abd
        a, b = lexical(["AB"], ["abc", "abd"])
        z = 1 + math.log(3 / 2)
        np.testing.assert_allclose(a, 1 / math.sqrt(1 + 2 * z * z), atol=eps, rtol=0)
        np.testing.assert_array_equal(a, lexical(["AB"], ["abc", "abd"])[0])
        validate(a, "tfidf", (1, 2))

    def test_jaccard(self):
        b = lexical(["abc", "ab", "a"], ["abd", "abc"])[1]
        np.testing.assert_allclose(
            b, [[1 / 5, 1], [1 / 3, 1 / 3], [0, 0]], rtol=0, atol=eps
        )
        self.assertEqual(jac(set(), set()), 0)
        validate(b, "jaccard", (3, 2))

    def test_ranks(self):
        p, t = rank(np.array([1, 1, 0]), ["b", "a", "c"], 1)
        self.assertEqual(t, {1})
        np.testing.assert_equal(p, [75, 75, 0])

    def test_stats(self):
        x = [1.0, -2.0, 4.0, 3.0]
        r = stats(x)
        p = (
            sum(
                abs(sum(a * b for a, b in zip(x, s))) >= abs(sum(x))
                for s in itertools.product([-1, 1], repeat=4)
            )
            / 16
        )
        self.assertEqual(r["p"], p)
        rng = np.random.default_rng(cfg["seed"])
        v = sorted(
            statistics.mean(x[j] for j in rng.integers(4, size=4)) for _ in range(20000)
        )
        np.testing.assert_allclose(
            r["ci"],
            [v[499] * 0.025 + v[500] * 0.975, v[19499] * 0.975 + v[19500] * 0.025],
        )
        np.testing.assert_allclose(holm([0.04, 0.01, 0.03]), [0.06, 0.03, 0.06])

    def test_bad(self):
        for v in [np.nan, np.inf, 1.01, -0.01]:
            self.assertRaises(AssertionError, validate, np.array([v]), "tfidf", (1,))

    def test_sbert(self):
        net = model()
        s = "기업 AX 업무 개선"
        items = [("q", "a", s), ("c", "b", "ABC 업무 처리. " * 80)]
        z, L = embed(net, items)
        w, _ = embed(net, items)
        e = net.encode([s], normalize_embeddings=True, show_progress_bar=False)[0]
        diff = float(np.max(abs(z - w)))
        self.assertLessEqual(diff, cfg["repeat_atol"])
        np.testing.assert_allclose(z[0], e, rtol=0, atol=cfg["repeat_atol"])
        self.assertGreater(len(L), 2)
        validate(z @ z.T, "sbert", (2, 2))
        self.assertEqual(sum(r["effective"] for r in L[1:]), L[-1]["total"])
        pilot.update(
            repeat_max_abs=diff,
            reference_max_abs=float(max(abs(e - z[0]))),
            long_tokens=L[-1]["total"],
            chunks=len(L) - 1,
            capacity=L[0]["limit"],
            dimension=len(e),
        )

    def test_resources(self):
        pilot.update(
            python=sys.version,
            platform=platform.platform(),
            free_bytes=shutil.disk_usage(".").free,
            available_KiB=int(
                next(
                    l
                    for l in P("/proc/meminfo").read_text().splitlines()
                    if l.startswith("MemAvailable")
                ).split()[1]
            ),
        )
        self.assertGreater(pilot["available_KiB"], 1000000)
        self.assertGreater(pilot["free_bytes"], 500000000)


pilot = {}
if __name__ == "__main__":
    t = time.perf_counter()
    r = unittest.main(exit=False).result
    pilot.update(
        status="PASS" if r.wasSuccessful() else "FAIL",
        tests=r.testsRun,
        frozen={
            f: sha(f)
            for f in [
                "score.py",
                "compare.py",
                "prepare.py",
                "test_eval.py",
                "experiment_config.json",
            ]
        },
    )
    save("pilot_results.json", pilot)
    log("7-5", t, status=pilot["status"])
    sys.exit(not r.wasSuccessful())
