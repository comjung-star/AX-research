from data import OUT, ML, Z, F, require, save, read, digest, checked
import numpy as np
import hashlib, math, json, warnings
from pathlib import Path
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning

BGE = OUT / "models/bge"
GTE = OUT / "models/gte"


def files(root):
    return {
        str(p.relative_to(root)): digest(p)
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".cache" not in p.parts
    }


def download(paper):
    from huggingface_hub import snapshot_download, model_info

    fp = json.loads(
        checked(
            paper / "config/embedding_model.json",
            "07d07dddf407c88cc4ac5fe79cb998009a9f490c",
        )
    )
    for path, name, ref, patterns in [
        (BGE, ML["encoder"], model_info(ML["encoder"]).sha, list(fp["model_sha256"])),
        (
            GTE,
            Z["model"],
            Z["revision"],
            ["*.json", "*.safetensors", "*.model", "*.txt", "*.bpe"],
        ),
    ]:
        info = model_info(name, revision=ref, files_metadata=True)
        require(info.sha == ref, "revision")
        snapshot_download(name, revision=ref, allow_patterns=patterns, local_dir=path)
        hashes = files(path)
        if path == BGE:
            require(hashes == fp["model_sha256"], "BGE fingerprint")
        else:
            remote = {s.rfilename: s for s in info.siblings}
            require(any(k.endswith(".safetensors") for k in hashes), "weights")
            for k, h in hashes.items():
                s = remote[k]
                if s.lfs:
                    require(h == s.lfs.sha256, k)
                else:
                    checked(path / k, s.blob_id)
        save(OUT / (path.name + ".json"), dict(model=name, revision=ref, hashes=hashes))


def features(q, d):
    q, d = map(np.asarray, (q, d))
    require(q.shape == d.shape and q.ndim == 2 and q.shape[1] == 1024, "dimensions")
    for x in (q, d):
        require(np.allclose(np.linalg.norm(x, axis=1), 1, atol=1e-5), "norm")
    return np.column_stack(((q * d).sum(axis=1), abs(q - d), q * d))


def matrix(part):
    import torch
    from transformers import AutoModel, AutoTokenizer

    cache = OUT / "vectors"
    cache.mkdir(exist_ok=True)
    texts = list(dict.fromkeys(r[k] for r in part for k in ("q", "d")))

    def path(t):
        return cache / (hashlib.sha256(t.encode()).hexdigest() + ".npy")

    missing = [t for t in texts if not path(t).exists()]
    stats = OUT / "cache_log.json"
    save(
        stats,
        (read(stats) if stats.exists() else [])
        + [dict(texts=len(texts), misses=len(missing), batch=8)],
    )
    if missing:
        torch.manual_seed(20261028)
        torch.set_num_threads(4)
        tok = AutoTokenizer.from_pretrained(BGE, local_files_only=True)
        model = (
            AutoModel.from_pretrained(
                BGE,
                local_files_only=True,
                use_safetensors=False,
                trust_remote_code=False,
            )
            .float()
            .eval()
        )
        with torch.inference_mode():
            for i in range(0, len(missing), 8):
                batch = missing[i : i + 8]
                x = tok(batch, padding=True, return_tensors="pt")
                v = model(**x).last_hidden_state[:, 0]
                for t, a in zip(batch, torch.nn.functional.normalize(v).numpy()):
                    np.save(path(t), a)
    bank = {t: np.load(path(t), allow_pickle=False) for t in texts}
    return features(*[np.stack([bank[r[k]] for r in part]) for k in ("q", "d")])


def labels(t):
    return np.array([int(r["weak_label"]) for r in t])


def fit_lr(x, t, c):
    m = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=c, solver=ML["solver"], max_iter=ML["max_iter"]),
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        return m.fit(x, labels(t))


def gte(device, path=GTE):
    import torch
    from transformers import AutoModelForSequenceClassification

    if device == "cuda":
        require(torch.cuda.is_available(), "GPU unavailable")
    model, info = AutoModelForSequenceClassification.from_pretrained(
        path,
        local_files_only=True,
        use_safetensors=True,
        trust_remote_code=False,
        output_loading_info=True,
        dtype=torch.float32,
    )
    require(
        model.config.num_labels == 1
        and not info.get("missing_keys")
        and not info.get("mismatched_keys"),
        "GTE head/load",
    )
    return model.to(device)


def forward(model, tok, batch):
    x = tok(
        [r["q"] for r in batch],
        [r["d"] for r in batch],
        padding=True,
        truncation=False,
        return_tensors="pt",
    ).to(model.device)
    require(x["input_ids"].shape[1] <= 512, "token overflow")
    return model(**x).logits.squeeze(-1)


def predict(m, tok, t):
    import torch

    m.eval()
    b = F["batch_size"]
    with torch.inference_mode():
        s = (
            torch.cat([forward(m, tok, t[i : i + b]) for i in range(0, len(t), b)])
            .cpu()
            .numpy()
        )
    require(s.shape == (len(t),) and np.isfinite(s).all(), "logits")
    return s


def train_dl(t, tok, lr, epochs, seed, callback, *, device="cuda"):
    import torch
    from transformers import set_seed, get_linear_schedule_with_warmup

    set_seed(seed)
    require(device == "cuda" or (device == "cpu" and len(t) <= 18 and epochs == 1), "CPU pilot only")
    m = gte(device)
    opt = torch.optim.AdamW(m.parameters(), lr=lr, weight_decay=F["weight_decay"])
    b = F["batch_size"]
    step = b * F["gradient_accumulation"]
    # Same 3-epoch reference schedule even when stopping at a selected earlier epoch.
    total = math.ceil(len(t) / step) * max(F["epochs"])
    schedule = get_linear_schedule_with_warmup(
        opt, math.ceil(total * F["warmup_ratio"]), total
    )
    loss = torch.nn.BCEWithLogitsLoss(reduction="sum")
    rng = np.random.default_rng(seed)
    for epoch in range(1, epochs + 1):
        m.train()
        order = rng.permutation(len(t))
        for i in range(0, len(t), step):
            group = order[i : i + step]
            opt.zero_grad(set_to_none=True)
            for j in range(0, len(group), b):
                batch = [t[k] for k in group[j : j + b]]
                y = torch.tensor(labels(batch), device=m.device, dtype=torch.float32)
                (loss(forward(m, tok, batch), y) / len(group)).backward()
            torch.nn.utils.clip_grad_norm_(
                m.parameters(), F["max_grad_norm"], error_if_nonfinite=True
            )
            opt.step()
            schedule.step()
        callback(epoch, m)
