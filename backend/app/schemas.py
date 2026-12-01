from pydantic import BaseModel, EmailStr, Field
from typing import Optional

class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8)
    role: str = "student"

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class AnswerIn(BaseModel):
    question_id: str
    selected_option: str
    response_ms: Optional[int] = None

class FeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1500)
