"""Estimate the frozen grid's checkpoint footprint before committing to a full run."""
from pathlib import Path
import shutil, torch
from data import F, save, OUT
p=OUT/'pilot_gte/model.safetensors'
size=p.stat().st_size
copies=(len(F['epochs'])*len(F['learning_rate_grid'])+1)*len(F['seeds'])
disk=shutil.disk_usage(OUT)
save(OUT/'resources.json',dict(cpu_build=torch.__version__,cuda_available=torch.cuda.is_available(),
    gpu_count=torch.cuda.device_count(),gpu_memory_bytes=[torch.cuda.get_device_properties(i).total_memory for i in range(torch.cuda.device_count())],
    workspace_capacity=disk.total,free_bytes=disk.free,weight_bytes=size,
    candidate_and_selected_copies=copies,estimated_weight_bytes=size*copies,
    capacity_for_weights_only=disk.free>=size*copies))
