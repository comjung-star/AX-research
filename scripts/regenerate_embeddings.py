"""Optional fresh local BGE-M3 embedding generation. Not needed for frozen replay."""
import argparse, hashlib, json, os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
d=root/'docs/perspective-omission-validation20-20261110'
def main():
    p=argparse.ArgumentParser();p.add_argument('--model-dir',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if out.is_relative_to(root):p.error('Write generated embeddings outside the repository.')
    cfg=json.loads((root/'config/embedding_model.json').read_text())
    for name,expected in cfg['model_sha256'].items():
        with (a.model_dir/name).open('rb') as f:
            h=hashlib.file_digest(f,'sha256').hexdigest()
        if h!=expected:raise ValueError('Local model file does not match original fingerprint: '+name)
    for key in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_HUB_DISABLE_TELEMETRY'):os.environ[key]='1'
    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(4);torch.manual_seed(20261028);torch.use_deterministic_algorithms(True)
    model=SentenceTransformer(str(a.model_dir.resolve()),device='cpu',local_files_only=True);model.max_seq_length=4096
    with np.load(d/'vectors.npz',allow_pickle=False) as old:
        texts=old['texts'].tolist();expected=old['vectors']
    assert max(len(model.tokenizer.encode(t)) for t in texts)<=4096
    v=model.encode(texts,batch_size=8,normalize_embeddings=True,convert_to_numpy=True,show_progress_bar=False).astype(np.float32)
    assert v.shape==expected.shape and np.isfinite(v).all()
    with out.open('xb') as f:np.savez_compressed(f,texts=np.array(texts),vectors=v)
    print('Maximum absolute difference from archived embeddings:',float(np.max(np.abs(v-expected))))
if __name__=='__main__':main()
