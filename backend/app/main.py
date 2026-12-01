import json, random
from collections import defaultdict
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from .db import Base, engine as db_engine, get_db, SessionLocal
from .models import User, Interaction, Feedback, MasteryState
from .schemas import RegisterIn, LoginIn, AnswerIn, FeedbackIn
from .security import hash_password, verify_password, create_token, current_user, require_teacher
from .questions import QUESTIONS, SKILL_INFO
from .kt import engine as kt_engine

Base.metadata.create_all(bind=db_engine)
app = FastAPI(title="IntelliLearn AI API", version="1.0.0",
              description="Adaptive knowledge tracing prototype")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def seed_demo_users():
    db = SessionLocal()
    try:
        defaults = [
            ("Demo Student","student@intellilearn.demo","Student123!","student"),
            ("Demo Teacher","teacher@intellilearn.demo","Teacher123!","teacher")
        ]
        for name,email,password,role in defaults:
            if not db.query(User).filter(User.email==email).first():
                db.add(User(name=name,email=email,password_hash=hash_password(password),role=role))
        db.commit()
    finally:
        db.close()
seed_demo_users()

@app.get("/")
def root():
    return {"name":"IntelliLearn AI","status":"running","docs":"/docs"}

@app.get("/health")
def health():
    return {"status":"ok","models":["BKT","Logistic Regression","Random Forest","DKT (LSTM)"],
            "online_model":"BKT","trained_artifacts_available":( __import__("pathlib").Path(__file__).resolve().parents[1]/"artifacts"/"dkt_lstm.pt").exists()}

@app.post("/auth/register")
def register(payload: RegisterIn, db: Session=Depends(get_db)):
    if payload.role not in ("student","teacher"):
        raise HTTPException(400,"Role must be student or teacher")
    if db.query(User).filter(User.email==payload.email).first():
        raise HTTPException(409,"Email already registered")
    user = User(name=payload.name,email=payload.email,password_hash=hash_password(payload.password),role=payload.role)
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token":create_token(user),"token_type":"bearer","user":user_out(user)}

@app.post("/auth/login")
def login(payload: LoginIn, db: Session=Depends(get_db)):
    user = db.query(User).filter(User.email==payload.email).first()
    if not user or not verify_password(payload.password,user.password_hash):
        raise HTTPException(401,"Incorrect email or password")
    return {"access_token":create_token(user),"token_type":"bearer","user":user_out(user)}

def user_out(user):
    return {"id":user.id,"name":user.name,"email":user.email,"role":user.role}

@app.get("/auth/me")
def me(user: User=Depends(current_user)):
    return user_out(user)

@app.get("/questions")
def get_questions(user: User=Depends(current_user)):
    # Never expose answer keys in the question list.
    return [{"id":q["id"],"topic":q["topic"],"skill_ids":q["skill_ids"],
             "difficulty":q["difficulty"],"prompt":q["prompt"],"options":q["options"]}
            for q in QUESTIONS]

@app.post("/quiz/answer")
def submit_answer(payload: AnswerIn, db: Session=Depends(get_db), user: User=Depends(current_user)):
    q = next((item for item in QUESTIONS if item["id"]==payload.question_id),None)
    if not q: raise HTTPException(404,"Question not found")
    if payload.selected_option not in q["options"]: raise HTTPException(400,"Invalid option")
    correct = payload.selected_option == q["answer"]
    probs = []
    skill_results = []
    for skill in q["skill_ids"]:
        state = db.query(MasteryState).filter_by(user_id=user.id,skill_id=skill).first()
        prior = state.mastery if state else kt_engine.params(skill)["L0"]
        attempts = state.attempts if state else 0
        pred, model_name = kt_engine.predict(skill,prior,attempts,0.5,None)
        _, after = kt_engine.update_bkt(prior,correct,skill)
        probs.append(pred)
        if state:
            state.mastery=after; state.attempts += 1
        else:
            db.add(MasteryState(user_id=user.id,skill_id=skill,mastery=after,attempts=1))
        skill_results.append({"skill_id":skill,"skill_name":SKILL_INFO.get(skill,{}).get("name",skill),
                              "predicted_correct_probability":round(pred,4),
                              "mastery_after":round(after,4)})
    event = Interaction(user_id=user.id,question_id=q["id"],skill_ids=json.dumps(q["skill_ids"]),
                        correct=correct,response_ms=payload.response_ms,
                        predicted_probability=float(sum(probs)/len(probs)),model_name="BKT")
    db.add(event); db.commit()
    return {"correct":correct,"correct_option":q["answer"],"explanation":q["explanation"],
            "skills":skill_results,"overall_predicted_probability":round(sum(probs)/len(probs),4)}

@app.get("/dashboard/student")
def student_dashboard(db: Session=Depends(get_db), user: User=Depends(current_user)):
    states=db.query(MasteryState).filter_by(user_id=user.id).all()
    total=db.query(Interaction).filter_by(user_id=user.id).count()
    correct=db.query(Interaction).filter_by(user_id=user.id,correct=True).count()
    mastery=[{"skill_id":s.skill_id,"skill_name":SKILL_INFO.get(s.skill_id,{}).get("name",s.skill_id),
              "mastery":round(s.mastery,4),"attempts":s.attempts,
              "status":"Needs practice" if s.mastery<.4 else "Developing" if s.mastery<.75 else "Stronger"}
             for s in states]
    return {"student":user_out(user),"total_attempts":total,"correct_answers":correct,
            "accuracy":round(correct/total,4) if total else 0,"mastery":sorted(mastery,key=lambda x:x["mastery"])}

@app.get("/recommendations")
def recommendations(db: Session=Depends(get_db), user: User=Depends(current_user)):
    states={s.skill_id:s for s in db.query(MasteryState).filter_by(user_id=user.id).all()}
    question_pool=[]
    for q in QUESTIONS:
        for skill in q["skill_ids"]:
            mastery=states[skill].mastery if skill in states else kt_engine.params(skill)["L0"]
            question_pool.append((mastery,q["difficulty"],q,skill))
    question_pool.sort(key=lambda x:(x[0],x[1]))
    chosen=[]; seen=set()
    for mastery,difficulty,q,skill in question_pool:
        if q["id"] in seen: continue
        seen.add(q["id"])
        chosen.append({"question_id":q["id"],"topic":q["topic"],
                       "skill_id":skill,"skill_name":SKILL_INFO.get(skill,{}).get("name",skill),
                       "estimated_mastery":round(mastery,3),"reason":"Prioritised because this skill has a lower estimated mastery.",
                       "difficulty":difficulty})
        if len(chosen)==3: break
    return {"recommendations":chosen,"policy":"Lowest estimated mastery with available demo questions",
            "notice":"A heuristic recommendation, not a validated pedagogical intervention."}

@app.post("/feedback")
def submit_feedback(payload: FeedbackIn, db: Session=Depends(get_db), user: User=Depends(current_user)):
    db.add(Feedback(user_id=user.id,rating=payload.rating,comment=payload.comment))
    db.commit()
    return {"saved":True}

@app.get("/teacher/class")
def teacher_class(db: Session=Depends(get_db), user: User=Depends(require_teacher)):
    students=db.query(User).filter_by(role="student").all()
    rows=[]
    for student in students:
        events=db.query(Interaction).filter_by(user_id=student.id).all()
        states=db.query(MasteryState).filter_by(user_id=student.id).all()
        rows.append({"student":student.name,"email":student.email,"attempts":len(events),
                     "accuracy":round(sum(int(e.correct) for e in events)/len(events),3) if events else 0,
                     "average_mastery":round(sum(s.mastery for s in states)/len(states),3) if states else 0})
    return {"students":rows,"student_count":len(rows)}

@app.get("/privacy/export")
def export_my_data(db: Session=Depends(get_db), user: User=Depends(current_user)):
    events=db.query(Interaction).filter_by(user_id=user.id).all()
    states=db.query(MasteryState).filter_by(user_id=user.id).all()
    return {"user":user_out(user),
            "interactions":[{"question_id":e.question_id,"skill_ids":json.loads(e.skill_ids),
                             "correct":e.correct,"created_at":str(e.created_at)} for e in events],
            "mastery":[{"skill_id":s.skill_id,"mastery":s.mastery,"attempts":s.attempts} for s in states]}

@app.delete("/privacy/account")
def delete_my_account(db: Session=Depends(get_db), user: User=Depends(current_user)):
    db.query(Interaction).filter_by(user_id=user.id).delete()
    db.query(MasteryState).filter_by(user_id=user.id).delete()
    db.query(Feedback).filter_by(user_id=user.id).delete()
    db.delete(user); db.commit()
    return {"deleted":True}
