import json
from pathlib import Path
import numpy as np
from .config import ARTIFACT_DIR

DEFAULT_BKT = {"L0":0.20, "T":0.12, "G":0.20, "S":0.10}

class KnowledgeEngine:
    def __init__(self):
        self.bkt_params = {}
        self.lr = None
        self.rf = None
        self.dkt = None
        self.dkt_skill_map = {}
        p = ARTIFACT_DIR / "bkt_parameters.json"
        if p.exists():
            try:
                raw = json.loads(p.read_text())
                self.bkt_params = {str(k): dict(zip(["L0","T","G","S"], v)) for k,v in raw.items()}
            except Exception:
                self.bkt_params = {}

    def params(self, skill):
        return self.bkt_params.get(str(skill), DEFAULT_BKT)

    def update_bkt(self, prior, correct, skill):
        p = self.params(skill)
        g, s, learn = p["G"], p["S"], p["T"]
        pred = prior*(1-s) + (1-prior)*g
        pred = float(np.clip(pred, 1e-6, 1-1e-6))
        if correct:
            posterior = prior*(1-s)/pred
        else:
            posterior = prior*s/(1-pred)
        after = posterior + (1-posterior)*learn
        return pred, float(np.clip(after, 0.001, 0.999))

    def predict(self, skill, mastery, attempts, accuracy, last_response):
        # Optional trained classical models can be wired in after trainer export.
        # BKT remains the always-available online state updater.
        pred, _ = self.update_bkt(mastery, 0, skill)
        return pred, "BKT"

engine = KnowledgeEngine()
