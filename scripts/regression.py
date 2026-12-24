from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parents[1]
out=root/'results'/'rerun'; out.mkdir(parents=True,exist_ok=True)
for mode in ('A','B'):
    subprocess.run([sys.executable,str(root/'evidence/ablation_presolve.py'),str(root/'evidence/R37'),mode,str(out/f'{mode}.json')],check=True)
