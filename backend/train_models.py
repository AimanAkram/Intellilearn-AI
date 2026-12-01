"""Train BKT, Logistic Regression, Random Forest and DKT on ASSISTments Skill Builder.
Supports multi-skill cells such as '12_19' by expanding one source event into skill rows.
The split is by student, preventing the same learner appearing across splits.
"""
from pathlib import Path
import json, warnings
import numpy as np
import pandas as pd
import joblib
from scipy.optimize import minimize
from sklearn.model_selection import GroupShuffleSplit
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score, accuracy_score, f1_score, log_loss, precision_score, recall_score
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from app.config import DATA_DIR, ARTIFACT_DIR

SEED=42
CSV=DATA_DIR/"skill_builder_data_corrected_collapsed.csv"
ARTIFACT_DIR.mkdir(exist_ok=True)
if not CSV.exists():
    raise FileNotFoundError(f"Place the official CSV at {CSV}")
raw=pd.read_csv(CSV,encoding="latin-1",low_memory=False)
required=["user_id","order_id","skill_id","correct"]
missing=[c for c in required if c not in raw]
if missing: raise ValueError(f"Missing columns: {missing}")

df=raw.copy()
if "original" in df: df=df[pd.to_numeric(df.original,errors="coerce").eq(1)]
df=df.dropna(subset=required)
df["correct"]=pd.to_numeric(df.correct,errors="coerce")
df["order_id"]=pd.to_numeric(df.order_id,errors="coerce")
df=df[df.correct.isin([0,1]) & df.order_id.notna()].copy()
df["user_id"]=df.user_id.astype(str)
# Expand multi-skill event values such as '12_19' into skill-specific rows.
df["skill_id"]=df.skill_id.astype(str).str.strip()
df["skill_id"]=df.skill_id.str.split(r"[_;,|]")
df=df.explode("skill_id")
df["skill_id"]=df.skill_id.str.strip().str.replace(r"\.0+$","",regex=True)
df=df[df.skill_id.str.fullmatch(r"\d+")].copy()
df["correct"]=df.correct.astype(int)
df=df.sort_values(["user_id","order_id"]).drop_duplicates(["user_id","order_id","skill_id"]).reset_index(drop=True)
if len(df)<100: raise ValueError("Too few valid rows after cleaning; inspect skill_id format.")

split=GroupShuffleSplit(n_splits=1,test_size=.15,random_state=SEED)
trv_idx,te_idx=next(split.split(df,groups=df.user_id))
trv,te=df.iloc[trv_idx].copy(),df.iloc[te_idx].copy()
split2=GroupShuffleSplit(n_splits=1,test_size=.1765,random_state=SEED)
tr_idx,va_idx=next(split2.split(trv,groups=trv.user_id))
tr,va=trv.iloc[tr_idx].copy(),trv.iloc[va_idx].copy()
common=set(tr.skill_id.unique())
tr=tr[tr.skill_id.isin(common)].copy(); va=va[va.skill_id.isin(common)].copy(); te=te[te.skill_id.isin(common)].copy()

def features(frame):
    x=frame.sort_values(["user_id","order_id"]).copy()
    for keys,prefix in [(["user_id"],"student"),(["user_id","skill_id"],"ss")]:
        g=x.groupby(keys,sort=False).correct
        x[prefix+"_n"]=g.cumcount()
        x[prefix+"_correct"]=g.cumsum()-x.correct
        x[prefix+"_accuracy"]=(x[prefix+"_correct"]+1)/(x[prefix+"_n"]+2)
        x[prefix+"_last"]=g.shift().fillna(.5)
    return x
trf,vaf,tef=map(features,[tr,va,te])
num=["student_n","student_correct","student_accuracy","student_last","ss_n","ss_correct","ss_accuracy","ss_last"]
cols=["skill_id"]+num
pre=ColumnTransformer([("skill",OneHotEncoder(handle_unknown="ignore"),["skill_id"]),
                       ("num",StandardScaler(),num)])
lr=make_pipeline(pre,LogisticRegression(max_iter=500,class_weight="balanced",random_state=SEED))
rf=make_pipeline(pre,RandomForestClassifier(n_estimators=150,max_depth=14,min_samples_leaf=8,
                                             class_weight="balanced_subsample",n_jobs=-1,random_state=SEED))
lr.fit(trf[cols],trf.correct); rf.fit(trf[cols],trf.correct)

# BKT per skill: L0, learn, guess, slip
def step(L,y,p):
    L0,T,G,S=p
    py=L*(1-S)+(1-L)*G
    py=np.clip(py,1e-7,1-1e-7)
    post=L*(1-S)/py if y else L*S/(1-py)
    return float(np.clip(post+(1-post)*T,0,1)),float(py)
def nll(p, sequences):
    loss=0
    for seq in sequences:
        L=p[0]
        for y in seq:
            L,py=step(L,y,p); loss-=np.log(py if y else 1-py)
    return loss
bkt={}
for skill,g in tr.groupby("skill_id"):
    seqs=[gg.sort_values("order_id").correct.tolist() for _,gg in g.groupby("user_id")]
    fit=min([minimize(nll,np.array(start),args=(seqs,),method="L-BFGS-B",
                      bounds=[(.001,.999),(.001,.5),(.001,.49),(.001,.49)])
             for start in ([.2,.12,.2,.1],[.5,.08,.15,.15])],key=lambda z:z.fun)
    bkt[str(skill)]=fit.x.tolist()

# DKT LSTM; target event skill and label, input is previous (skill,response) tokens only.
try:
    import torch
    from torch import nn
    from torch.utils.data import Dataset,DataLoader
    torch.manual_seed(SEED)
    skills=sorted(tr.skill_id.unique()); smap={s:i for i,s in enumerate(skills)}
    class SeqDS(Dataset):
        def __init__(self,frame):
            self.rows=[]
            for _,g in frame.sort_values("order_id").groupby("user_id"):
                ss=[smap[s] for s in g.skill_id]; yy=g.correct.astype(int).tolist()
                for t in range(len(ss)):
                    start=max(0,t-50)
                    self.rows.append(([1+2*s+y for s,y in zip(ss[start:t],yy[start:t])],ss[t],yy[t]))
        def __len__(self): return len(self.rows)
        def __getitem__(self,i): return self.rows[i]
    def collate(batch):
        lens=torch.tensor([max(1,len(x[0])) for x in batch])
        mx=int(lens.max()); h=torch.zeros(len(batch),mx,dtype=torch.long)
        for i,(seq,_,_) in enumerate(batch):
            if seq: h[i,:len(seq)]=torch.tensor(seq)
        return h,lens,torch.tensor([x[1] for x in batch]),torch.tensor([x[2] for x in batch],dtype=torch.float32)
    class DKT(nn.Module):
        def __init__(self,n):
            super().__init__(); self.emb=nn.Embedding(2*n+1,32,padding_idx=0)
            self.lstm=nn.LSTM(32,48,batch_first=True); self.skill=nn.Embedding(n,48); self.bias=nn.Embedding(n,1)
        def forward(self,h,lens,s):
            p=nn.utils.rnn.pack_padded_sequence(self.emb(h),lens.cpu(),batch_first=True,enforce_sorted=False)
            _,(hn,_)=self.lstm(p); z=hn[-1]
            return (z*self.skill(s)).sum(1)/(48**.5)+self.bias(s).squeeze(1)
    train_dl=DataLoader(SeqDS(tr),batch_size=256,shuffle=True,collate_fn=collate)
    val_dl=DataLoader(SeqDS(va),batch_size=256,shuffle=False,collate_fn=collate)
    model=DKT(len(skills)); opt=torch.optim.Adam(model.parameters(),lr=.001); loss_fn=nn.BCEWithLogitsLoss()
    best=float("inf"); best_state=None
    for epoch in range(5):
        model.train()
        for h,l,s,y in train_dl:
            opt.zero_grad(); loss=loss_fn(model(h,l,s),y); loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),5); opt.step()
        model.eval(); ys=[]; ps=[]
        with torch.no_grad():
            for h,l,s,y in val_dl:
                ys.extend(y.numpy()); ps.extend(torch.sigmoid(model(h,l,s)).numpy())
        vl=log_loss(ys,np.clip(ps,1e-6,1-1e-6),labels=[0,1])
        print(f"DKT epoch {epoch+1}: validation logloss {vl:.4f}")
        if vl<best: best=vl; best_state={k:v.detach().clone() for k,v in model.state_dict().items()}
    model.load_state_dict(best_state)
    torch.save({"state_dict":model.state_dict(),"skill_to_idx":smap,"num_skills":len(skills)},
               ARTIFACT_DIR/"dkt_lstm.pt")
except ImportError:
    print("PyTorch unavailable: DKT training skipped. Install torch and rerun.")

def bkt_probs(frame):
    out=[]
    for _,g in frame.sort_values(["user_id","order_id"]).groupby("user_id"):
        state={}
        for _,r in g.iterrows():
            skill=str(r.skill_id); p=bkt.get(skill,[.2,.12,.2,.1]); L=state.get(skill,p[0])
            Lnew,py=step(L,int(r.correct),p); out.append((r.name,py)); state[skill]=Lnew
    return pd.Series(dict(out)).reindex(frame.index).to_numpy()

def metrics(y,p):
    p=np.clip(np.asarray(p),1e-6,1-1e-6); y=np.asarray(y)
    return {"accuracy":accuracy_score(y,p>=.5),"precision":precision_score(y,p>=.5,zero_division=0),
            "recall":recall_score(y,p>=.5,zero_division=0),"f1":f1_score(y,p>=.5,zero_division=0),
            "log_loss":log_loss(y,p,labels=[0,1]),
            "roc_auc":roc_auc_score(y,p) if len(np.unique(y))>1 else None}
preds={"Logistic Regression":lr.predict_proba(tef[cols])[:,1],
       "Random Forest":rf.predict_proba(tef[cols])[:,1],"BKT":bkt_probs(te)}
result={name:metrics(te.correct,p) for name,p in preds.items()}
joblib.dump(lr,ARTIFACT_DIR/"logistic_regression.joblib")
joblib.dump(rf,ARTIFACT_DIR/"random_forest.joblib")
(ARTIFACT_DIR/"bkt_parameters.json").write_text(json.dumps(bkt,indent=2))
(ARTIFACT_DIR/"test_metrics.json").write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
print("Saved artifacts to",ARTIFACT_DIR)
