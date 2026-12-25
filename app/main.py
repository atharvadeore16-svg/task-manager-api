from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import auth, models, schemas
from .database import Base, engine, get_db

Base.metadata.create_all(engine)
app = FastAPI(title="Task Manager API")


@app.post("/signup", response_model=schemas.UserOut, status_code=201)
def signup(data: schemas.UserCreate, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(models.User).where(models.User.email == email)):
        raise HTTPException(400, "Email already registered")
    user = models.User(email=email, hashed_password=auth.hash_password(data.password))
    db.add(user)
    db.commit()
    return user


@app.post("/login", response_model=schemas.Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(models.User).where(models.User.email == form.username.lower()))
    if not user or not auth.verify_password(form.password, user.hashed_password):
        raise HTTPException(401, "Wrong email or password")
    return schemas.Token(access_token=auth.create_token(user.id))


def get_own_task(task_id: int, user: models.User = Depends(auth.get_current_user),
                 db: Session = Depends(get_db)) -> models.Task:
    task = db.get(models.Task, task_id)
    if task is None or task.owner_id != user.id:
        raise HTTPException(404, "Task not found")
    return task


@app.post("/tasks", response_model=schemas.TaskOut, status_code=201)
def create_task(data: schemas.TaskIn, user: models.User = Depends(auth.get_current_user),
                db: Session = Depends(get_db)):
    task = models.Task(**data.model_dump(), owner_id=user.id)
    db.add(task)
    db.commit()
    return task


@app.get("/tasks", response_model=list[schemas.TaskOut])
def list_tasks(user: models.User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(models.Task).where(models.Task.owner_id == user.id)).all()


@app.get("/tasks/{task_id}", response_model=schemas.TaskOut)
def read_task(task: models.Task = Depends(get_own_task)):
    return task


@app.put("/tasks/{task_id}", response_model=schemas.TaskOut)
def update_task(data: schemas.TaskIn, task: models.Task = Depends(get_own_task),
                db: Session = Depends(get_db)):
    for key, value in data.model_dump().items():
        setattr(task, key, value)
    db.commit()
    return task


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task: models.Task = Depends(get_own_task), db: Session = Depends(get_db)):
    db.delete(task)
    db.commit()
