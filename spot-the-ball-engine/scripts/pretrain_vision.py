"""Self-supervised pre-training from real football photos: detect the real ball, erase it, learn its centre.

  python scripts/pretrain_vision.py --src data/pretrain_raw

This runs src.pretrain_synthetic (ball found with OpenCV circle detection, erased with OpenCV inpainting),
then retrains the engine with those rows added (python -m src.train --with-synthetic). The engine's vision
branch is a fusion of measured maps rather than a ConvNeXt/HRNet backbone: those pretrained weights can't be
downloaded where this was built, and 28 judged rounds can't train one from scratch.
"""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = sys.argv[1:]
subprocess.run([sys.executable, '-m', 'src.pretrain_synthetic', *args], cwd=ROOT, check=True)
subprocess.run([sys.executable, '-m', 'src.train', '--with-synthetic'], cwd=ROOT, check=True)
