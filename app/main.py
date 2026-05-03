"""Main FastAPI application for DNA Sequence Manager API."""

# pylint: disable=missing-function-docstring

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import Base, SessionLocal, engine
from app.dna_utils import (
    clean_sequence,
    get_complement,
    get_gc_content,
    get_reverse_complement,
    transcribe_dna_to_rna,
    validate_dna,
)
from app.security import (
    ALGORITHM,
    SECRET_KEY,
    create_access_token,
    get_password_hash,
    verify_password,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="DNA Sequence Manager API")
app.mount("/static", StaticFiles(directory="static"), name="static")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str | None = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError as exc:
        raise credentials_exception from exc

    user = db.query(models.User).filter(models.User.username == username).first()
    if user is None:
        raise credentials_exception

    return user


@app.get("/")
def root():
    return {
        "message": "DNA Sequence Manager API is running"
    }


@app.get("/app", include_in_schema=False)
def serve_app():
    return FileResponse("static/index.html")


@app.post("/auth/register", response_model=schemas.UserOut)
def register_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(models.User).filter(
        (models.User.username == user.username) | (models.User.email == user.email)
    ).first()

    if existing_user:
        raise HTTPException(status_code=400, detail="Username or email already exists")

    new_user = models.User(
        username=user.username,
        email=user.email,
        hashed_password=get_password_hash(user.password)
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user


@app.post("/auth/login", response_model=schemas.Token)
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(
        models.User.username == form_data.username
    ).first()

    if not user:
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    if not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    access_token = create_access_token(data={"sub": user.username})

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


@app.get("/users/me", response_model=schemas.UserOut)
def read_users_me(current_user: models.User = Depends(get_current_user)):
    return current_user


@app.post("/projects", response_model=schemas.ProjectOut)
def create_project(
    project: schemas.ProjectCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    new_project = models.Project(
        name=project.name,
        description=project.description,
        owner_id=current_user.id
    )

    db.add(new_project)
    db.commit()
    db.refresh(new_project)

    return new_project


@app.get("/projects", response_model=list[schemas.ProjectOut])
def read_projects(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    projects = db.query(models.Project).filter(
        models.Project.owner_id == current_user.id
    ).all()

    return projects


@app.get("/projects/{project_id}", response_model=schemas.ProjectOut)
def read_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    project = db.query(models.Project).filter(
        models.Project.id == project_id,
        models.Project.owner_id == current_user.id
    ).first()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    return project


@app.put("/projects/{project_id}", response_model=schemas.ProjectOut)
def update_project(
    project_id: int,
    project_update: schemas.ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    project = db.query(models.Project).filter(
        models.Project.id == project_id,
        models.Project.owner_id == current_user.id
    ).first()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if project_update.name is not None:
        project.name = project_update.name

    if project_update.description is not None:
        project.description = project_update.description

    db.commit()
    db.refresh(project)

    return project


@app.delete("/projects/{project_id}")
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    project = db.query(models.Project).filter(
        models.Project.id == project_id,
        models.Project.owner_id == current_user.id
    ).first()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    db.query(models.Sequence).filter(
        models.Sequence.project_id == project_id,
        models.Sequence.owner_id == current_user.id
    ).delete(synchronize_session=False)

    db.delete(project)
    db.commit()

    return {"message": "Project deleted"}


@app.post("/sequences", response_model=schemas.SequenceOut)
def create_sequence(
    sequence_data: schemas.SequenceCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    project = db.query(models.Project).filter(
        models.Project.id == sequence_data.project_id,
        models.Project.owner_id == current_user.id
    ).first()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    cleaned_sequence = clean_sequence(sequence_data.sequence)

    if not validate_dna(cleaned_sequence):
        raise HTTPException(status_code=400, detail="Sequence must contain only A, T, G, C")

    new_sequence = models.Sequence(
        name=sequence_data.name,
        sequence=cleaned_sequence,
        project_id=sequence_data.project_id,
        owner_id=current_user.id
    )

    db.add(new_sequence)
    db.commit()
    db.refresh(new_sequence)

    return new_sequence


@app.get("/sequences", response_model=list[schemas.SequenceOut])
def read_sequences(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    sequences = db.query(models.Sequence).filter(
        models.Sequence.owner_id == current_user.id
    ).all()

    return sequences


@app.get("/sequences/{sequence_id}", response_model=schemas.SequenceOut)
def read_sequence(
    sequence_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    sequence = db.query(models.Sequence).filter(
        models.Sequence.id == sequence_id,
        models.Sequence.owner_id == current_user.id
    ).first()

    if not sequence:
        raise HTTPException(status_code=404, detail="Sequence not found")

    return sequence


@app.put("/sequences/{sequence_id}", response_model=schemas.SequenceOut)
def update_sequence(
    sequence_id: int,
    sequence_update: schemas.SequenceUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    sequence = db.query(models.Sequence).filter(
        models.Sequence.id == sequence_id,
        models.Sequence.owner_id == current_user.id
    ).first()

    if not sequence:
        raise HTTPException(status_code=404, detail="Sequence not found")

    if sequence_update.project_id is not None:
        project = db.query(models.Project).filter(
            models.Project.id == sequence_update.project_id,
            models.Project.owner_id == current_user.id
        ).first()

        if not project:
            raise HTTPException(status_code=404, detail="Target project not found")

        sequence.project_id = sequence_update.project_id

    if sequence_update.name is not None:
        sequence.name = sequence_update.name

    if sequence_update.sequence is not None:
        cleaned_sequence = clean_sequence(sequence_update.sequence)

        if not validate_dna(cleaned_sequence):
            raise HTTPException(status_code=400, detail="Sequence must contain only A, T, G, C")

        sequence.sequence = cleaned_sequence

    db.commit()
    db.refresh(sequence)

    return sequence


@app.delete("/sequences/{sequence_id}")
def delete_sequence(
    sequence_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    sequence = db.query(models.Sequence).filter(
        models.Sequence.id == sequence_id,
        models.Sequence.owner_id == current_user.id
    ).first()

    if not sequence:
        raise HTTPException(status_code=404, detail="Sequence not found")

    db.delete(sequence)
    db.commit()

    return {"message": "Sequence deleted"}


@app.post("/sequences/{sequence_id}/analyze", response_model=schemas.SequenceAnalysisOut)
def analyze_sequence(
    sequence_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    sequence = db.query(models.Sequence).filter(
        models.Sequence.id == sequence_id,
        models.Sequence.owner_id == current_user.id
    ).first()

    if not sequence:
        raise HTTPException(status_code=404, detail="Sequence not found")

    cleaned_sequence = clean_sequence(sequence.sequence)

    if not validate_dna(cleaned_sequence):
        raise HTTPException(status_code=400, detail="Stored sequence is invalid")

    return {
        "original_sequence": sequence.sequence,
        "cleaned_sequence": cleaned_sequence,
        "length": len(cleaned_sequence),
        "gc_content": get_gc_content(cleaned_sequence),
        "complement": get_complement(cleaned_sequence),
        "reverse_complement": get_reverse_complement(cleaned_sequence),
        "rna_transcript": transcribe_dna_to_rna(cleaned_sequence),
    }
