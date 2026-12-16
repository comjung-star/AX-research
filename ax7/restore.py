"""Restore only the listed files from a local Git object database."""

from prepare import *
import subprocess, sys
from huggingface_hub import hf_hub_download

root = P("../raw")
root.mkdir(exist_ok=True)
for name, r in read("sources.json").items():
    f = root / name
    if not f.exists():
        f.write_bytes(
            subprocess.check_output(
                ["git", "-C", sys.argv[1], "cat-file", "blob", r["sha"]]
            )
        )
m = read("model_manifest.json")
for f in m["files"]:
    hf_hub_download(m["model"], f, revision=m["revision"], local_dir="../model")
prepare()
