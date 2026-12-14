"""Explicit stages. Never start a training job from tests."""

import argparse, contextlib, importlib.metadata as md, os, platform, resource, sys, time, joblib, subprocess
from pathlib import Path
from data import (
    C,
    CONFIG,
    OUT,
    F,
    Z,
    checked,
    read,
    save,
    digest,
    external,
    prepare,
    require,
)
from models import BGE, GTE, files, download, matrix, predict, gte
from curves import tune, curves


def append(name, item):
    p = OUT / (name + ".json")
    save(p, (read(p) if p.exists() else []) + [item])


@contextlib.contextmanager
def timed(stage, device):
    start = time.perf_counter()
    ok = False
    gpu = (
        device == "cuda"
        and "torch" in sys.modules
        and sys.modules["torch"].cuda.is_available()
    )
    if gpu:
        sys.modules["torch"].cuda.reset_peak_memory_stats()
    try:
        yield
        ok = True
    finally:
        append(
            "execution_log",
            dict(
                stage=stage,
                success=ok,
                device=device,
                seconds=time.perf_counter() - start,
                process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                cuda_peak_bytes=(
                    sys.modules["torch"].cuda.max_memory_allocated() if gpu else None
                ),
            ),
        )


def environment(device):
    import torch

    for file in ("requirements.txt", "models.txt"):
        for line in Path(__file__).with_name(file).read_text().splitlines():
            if not line or line.startswith("#"):
                continue
            key, version = line.split("==")
            require(md.version(key).split("+")[0] == version, key)
    require(sys.version_info[:2] == (3, 12), "Python 3.12")
    return dict(
        python=sys.version,
        system=platform.platform(),
        device=device,
        cuda=torch.version.cuda,
        gpu=torch.cuda.get_device_name() if device == "cuda" else None,
        packages=sorted(f"{d.name}=={d.version}" for d in md.distributions()),
    )


def assets(device):
    lock = OUT / "environment.lock"
    env = environment(device)
    if lock.exists():
        require(read(lock) == env, "environment drift")
    else:
        save(lock, env)
    for path in (BGE, GTE):
        spec = read(OUT / (path.name + ".json"))
        require(spec["hashes"] == files(path), "model hashes")
        if path == GTE:
            require(spec["revision"] == Z["revision"], "revision")
    os.environ["HF_HUB_OFFLINE"] = "1"
    from transformers import AutoTokenizer

    return tuple(
        AutoTokenizer.from_pretrained(p, trust_remote_code=False, local_files_only=True)
        for p in (BGE, GTE)
    )


def signature():
    return {
        n: digest(OUT / n) for n in ["environment.lock", "gte.json", "bge.json"]
    } | {
        "config": digest(CONFIG),
        "code": {p.name: digest(p) for p in Path(__file__).parent.glob("*.py")},
    }


def selection_signature(stage):
    return dict(
        run=signature(),
        choice=digest(OUT / (stage + "_choice.json")),
        log=digest(OUT / (stage + "_selection.csv")),
        weights=digest(OUT / "lr.joblib") if stage == "ml" else files(OUT / "selected"),
    )


def checkpoint():
    return {
        n: digest(OUT / n)
        for n in [
            "lr.joblib",
            "ml_choice.json",
            "dl_choice.json",
            "training_config.lock.json",
            "diagnostic.json",
            "validation_learning_curves.csv",
            "ml_selection.csv",
            "dl_selection.csv",
        ]
    } | {"selected": files(OUT / "selected"), "signature": signature()}


def execute(args):
    stage, device, paper = args.stage, args.device, args.paper
    freeze = OUT / "checkpoint_manifest.json"
    if stage == "check":
        print([len(t) for t in external()])
        return
    if stage == "download":
        require(not freeze.exists(), "frozen")
        download(paper)
        return
    if stage in ("dl", "curves"):
        require(device == "cuda", "GPU required")
    if stage not in ("evaluate", "zero", "score-ml", "score-ft"):
        require(not freeze.exists(), "already frozen")
    b, g = assets(device)
    if stage == "smoke":
        t = prepare(external()[0][:2], b, g, "smoke")
        matrix(t)
        predict(gte(device), g, t)
        save(OUT / "smoke.json", signature())
        return
    require(read(OUT / "smoke.json") == signature(), "offline check required")
    if stage in ("evaluate", "zero", "score-ml", "score-ft"):
        require(read(freeze) == checkpoint(), "checkpoint drift")
        from evaluation import (
            inputs,
            grades,
            original,
            recommend,
            analyze,
            LR,
            ZERO,
            SEEDS,
        )

        part = prepare(inputs(paper), b, g, "evaluation")
        cases = {r["case_id"] for r in part}
        with timed("ABC frozen replay", "cpu"):
            require(
                sys.flags.optimize == 0 and not os.getenv("PYTHONOPTIMIZE"),
                "assertions disabled",
            )
            checked(
                paper / "scripts/replay_frozen_rankings.py",
                "e5fb763c3e1ffae38ced92982f6b60f58ddb8a41",
            )
            subprocess.run(
                [sys.executable, "scripts/replay_frozen_rankings.py"],
                cwd=paper,
                check=True,
            )
            recs = original(paper, cases)
        scores = {}
        if stage in ("evaluate", "score-ml"):
            with timed(LR, "cpu"):
                scores = {
                    LR: joblib.load(OUT / "lr.joblib").decision_function(matrix(part))
                }
        if stage in ("evaluate", "zero"):
            with timed(ZERO, device):
                scores[ZERO] = predict(gte(device), g, part)
        if stage in ("evaluate", "score-ft"):
            for name, seed in zip(SEEDS, F["seeds"]):
                with timed(name, device):
                    scores[name] = predict(
                        gte(device, OUT / "selected" / str(seed)), g, part
                    )
        if stage != "evaluate":
            recommend(part, scores, stage)
            return
        recs.update(recommend(part, scores))
        analyze(paper, recs, grades(paper, cases))
        save(OUT / "complete.json", dict(freeze=digest(freeze), eval=C["eval_inputs"]))
        return
    t, v = [prepare(p, b, g, k) for p, k in zip(external(), ("train", "validation"))]
    save(
        OUT / "input_hashes.json",
        dict(
            train=C["train_blob"],
            validation=C["validation_blob"],
            eval_expected=C["eval_inputs"],
            config=digest(CONFIG),
        ),
    )
    if stage in ("ml", "dl"):
        require(not (OUT / (stage + "_signature.json")).exists(), "already selected")
        tune(stage, t, v, g)
        save(OUT / (stage + "_signature.json"), selection_signature(stage))
        return
    require(
        read(OUT / "ml_signature.json") == selection_signature("ml")
        and read(OUT / "dl_signature.json") == selection_signature("dl"),
        "selection drift",
    )
    curves(t, v, g)
    save(
        OUT / "training_config.lock.json",
        dict(
            config=C, ml=read(OUT / "ml_choice.json"), dl=read(OUT / "dl_choice.json")
        ),
    )
    save(freeze, checkpoint())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "stage",
        choices=[
            "check",
            "download",
            "smoke",
            "ml",
            "dl",
            "curves",
            "evaluate",
            "zero",
            "score-ml",
            "score-ft",
        ],
    )
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--paper", type=Path, default=Path("paper"))
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    if not (OUT / "failures.json").exists():
        save(OUT / "failures.json", [])
    try:
        require(not (OUT / "complete.json").exists(), "run complete")
        failures = read(OUT / "failures.json")
        require(sum(r["stage"] == args.stage for r in failures) < 2, "retry limit")
        with timed(args.stage, args.device):
            execute(args)
    except Exception as e:
        reason = "GPU OOM" if "out of memory" in str(e).lower() else type(e).__name__
        append(
            "failures",
            dict(stage=args.stage, reason=reason, device=args.device, time=time.time()),
        )
        raise


if __name__ == "__main__":
    main()
