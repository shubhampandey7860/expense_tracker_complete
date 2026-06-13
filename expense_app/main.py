from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, DateTime, ForeignKey, func
from sqlalchemy.orm import declarative_base, sessionmaker, Session, relationship
from pydantic import BaseModel, EmailStr, Field
from datetime import date, datetime, timedelta, timezone
from typing import Optional, List,Union
from passlib.context import CryptContext
from jose import JWTError, jwt
import os 
from datetime import date as dt_date

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────
SECRET_KEY = os.getenv("SECRET_KEY", "changeme_super_secret_key_2025")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

DATABASE_URL = "sqlite:///./expense_tracker.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# ─────────────────────────────────────────────
# DB Models
# ─────────────────────────────────────────────
class User(Base):
    __tablename__ = "users"
    id         = Column(Integer, primary_key=True, index=True)
    name       = Column(String, nullable=False)
    email      = Column(String, unique=True, index=True, nullable=False)
    hashed_pw  = Column(String, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    expenses   = relationship("Expense", back_populates="owner", cascade="all, delete")


class Expense(Base):
    __tablename__ = "expenses"
    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    title      = Column(String, nullable=False)
    amount     = Column(Float, nullable=False)
    category   = Column(String, nullable=False)
    date       = Column(Date, nullable=False)
    note       = Column(String, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    owner      = relationship("User", back_populates="expenses")


Base.metadata.create_all(bind=engine)

# ─────────────────────────────────────────────
# Pydantic Schemas (Pydantic v2 Compliant)
# ─────────────────────────────────────────────
class UserCreate(BaseModel):
    name:     str
    email:    EmailStr
    password: str

class UserOut(BaseModel):
    id:    int
    name:  str
    email: str
    
    model_config = {"from_attributes": True}

class Token(BaseModel):
    access_token: str
    token_type:   str
    user:         UserOut

class ExpenseCreate(BaseModel):
    title:    str
    amount:   float = Field(..., gt=0)
    category: str
    date:     date
    note:     Optional[str] = ""

class ExpenseUpdate(BaseModel):
    title:    Optional[str]  = None
    amount:   Optional[float]= Field(None, gt=0)
    category: Optional[str]  = None
    # date:     Optional[date] = None
    # date: Union[date, None] = None
    date: Union[dt_date, None] = None
    note:     Optional[str]  = None

class ExpenseOut(BaseModel):
    id:       int
    title:    str
    amount:   float
    category: str
    date:     date
    note:     str
    
    model_config = {"from_attributes": True}

# ─────────────────────────────────────────────
# Auth Helpers
# ─────────────────────────────────────────────
def hash_password(pw: str) -> str:
    if len(pw.encode("utf-8")) > 72:
        raise ValueError("Password cannot exceed 72 bytes")
    return pwd_context.hash(pw)
    
def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(data: dict, expires_delta: timedelta = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": int(expire.timestamp())})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exc
    except JWTError:
        raise credentials_exc
    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise credentials_exc
    return user

# ─────────────────────────────────────────────
# FastAPI App Initialization
# ─────────────────────────────────────────────
app = FastAPI(title="Expense Tracker API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
# Serve UI Layout
# ─────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
def serve_ui():
    template_path = "templates/index.html"
    if not os.path.exists(template_path):
        return HTMLResponse("<h2>UI Index Template Missing. Ensure templates/index.html exists.</h2>", status_code=404)
    with open(template_path, "r", encoding="utf-8") as f:
        return f.read()

# ─────────────────────────────────────────────
# Auth Endpoints
# ─────────────────────────────────────────────
@app.post("/api/auth/register", response_model=Token, status_code=201)
def register(body: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(400, "Email already registered")
    user = User(name=body.name, email=body.email, hashed_pw=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": str(user.id)}, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    return Token(access_token=token, token_type="bearer", user=UserOut.model_validate(user))

@app.post("/api/auth/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form.username).first()
    if not user or not verify_password(form.password, user.hashed_pw):
        raise HTTPException(401, "Invalid email or password")
    token = create_access_token({"sub": str(user.id)}, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    return Token(access_token=token, token_type="bearer", user=UserOut.model_validate(user))

@app.get("/api/auth/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user

# ─────────────────────────────────────────────
# Expense Management Routes (Isolated Scope)
# ─────────────────────────────────────────────
@app.get("/api/expenses", response_model=List[ExpenseOut])
def list_expenses(
    category: Optional[str] = None,
    month:    Optional[int] = None,
    year:     Optional[int] = None,
    db:       Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    q = db.query(Expense).filter(Expense.user_id == current_user.id)
    if category:
        q = q.filter(Expense.category == category)
    if month:
        q = q.filter(func.strftime("%m", Expense.date) == f"{month:02d}")
    if year:
        q = q.filter(func.strftime("%Y", Expense.date) == str(year))
    return q.order_by(Expense.date.desc(), Expense.created_at.desc()).all()

@app.post("/api/expenses", response_model=ExpenseOut, status_code=201)
def create_expense(body: ExpenseCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    exp = Expense(**body.model_dump(), user_id=current_user.id)
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return exp

@app.put("/api/expenses/{eid}", response_model=ExpenseOut)
def update_expense(eid: int, body: ExpenseUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    exp = db.query(Expense).filter(Expense.id == eid, Expense.user_id == current_user.id).first()
    if not exp:
        raise HTTPException(404, "Expense not found")
        
    update_data = body.model_dump(exclude_unset=True)
    
    # Intercept parsing anomalies cleanly to ensure date widening transitions safely
    if "date" in update_data and isinstance(update_data["date"], str):
        try:
            update_data["date"] = date.fromisoformat(update_data["date"])
        except ValueError:
            raise HTTPException(422, "Invalid ISO date string layout format received")

    for k, v in update_data.items():
        setattr(exp, k, v)
        
    db.commit()
    db.refresh(exp)
    return exp

@app.delete("/api/expenses/{eid}")
def delete_expense(eid: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    exp = db.query(Expense).filter(Expense.id == eid, Expense.user_id == current_user.id).first()
    if not exp:
        raise HTTPException(404, "Expense not found")
    db.delete(exp)
    db.commit()
    return {"deleted": eid}

@app.get("/api/summary")
def summary(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    now = datetime.now(timezone.utc)
    current_month_str = f"{now.month:02d}"
    current_year_str = str(now.year)

    # Performance Patch: Aggregate everything inside SQLite to prevent loading raw row arrays into server RAM
    totals_query = db.query(
        func.sum(Expense.amount),
        func.count(Expense.id)
    ).filter(Expense.user_id == current_user.id).first()
    
    total_spent = totals_query[0] or 0.0
    total_count = totals_query[1] or 0

    month_query = db.query(
        func.sum(Expense.amount),
        func.count(Expense.id)
    ).filter(
        Expense.user_id == current_user.id,
        func.strftime("%m", Expense.date) == current_month_str,
        func.strftime("%Y", Expense.date) == current_year_str
    ).first()
    
    month_total = month_query[0] or 0.0
    month_count = month_query[1] or 0

    category_query = db.query(
        Expense.category,
        func.sum(Expense.amount)
    ).filter(Expense.user_id == current_user.id).group_by(Expense.category).all()
    
    by_cat = {cat: round(amt, 2) for cat, amt in category_query if amt is not None}

    return {
        "total":        round(total_spent, 2),
        "month_total":  round(month_total, 2),
        "by_category":  by_cat,
        "count":        total_count,
        "month_count":  month_count
    }


from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.requests import Request

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # This prints the EXACT field breakdown causing the 422 error in your terminal window
    print("--- 🚨 CRITICAL VALIDATION MISMATCH TRACE 🚨 ---")
    print(f"Request Body Received: {await request.body()}")
    print(f"Pydantic Validation Errors: {exc.errors()}")
    print("-----------------------------------------------")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
    )
