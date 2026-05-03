import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.main import app, get_db


SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

test_engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield


def register_default_user():
    return client.post(
        "/auth/register",
        json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "12345678",
        },
    )


def login_default_user():
    return client.post(
        "/auth/login",
        data={
            "username": "testuser",
            "password": "12345678",
        },
    )


def get_auth_headers():
    register_default_user()
    login_response = login_default_user()
    token = login_response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_project(headers):
    return client.post(
        "/projects",
        json={
            "name": "My first DNA project",
            "description": "Project for sequence storage",
        },
        headers=headers,
    )


def create_sequence(headers, project_id, sequence="ATGCCGTA"):
    return client.post(
        "/sequences",
        json={
            "name": "Sequence 1",
            "sequence": sequence,
            "project_id": project_id,
        },
        headers=headers,
    )


def test_register_user():
    response = register_default_user()

    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "testuser"
    assert data["email"] == "test@example.com"
    assert "id" in data


def test_register_duplicate_user_rejected():
    first_response = register_default_user()
    second_response = register_default_user()

    assert first_response.status_code == 200
    assert second_response.status_code == 400
    assert second_response.json()["detail"] == "Username or email already exists"


def test_login_and_read_current_user():
    register_default_user()

    login_response = login_default_user()
    assert login_response.status_code == 200

    token_data = login_response.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"

    headers = {"Authorization": f"Bearer {token_data['access_token']}"}
    me_response = client.get("/users/me", headers=headers)

    assert me_response.status_code == 200
    me_data = me_response.json()
    assert me_data["username"] == "testuser"
    assert me_data["email"] == "test@example.com"


def test_create_list_and_read_project():
    headers = get_auth_headers()

    create_response = create_project(headers)
    assert create_response.status_code == 200

    created_project = create_response.json()
    project_id = created_project["id"]
    assert created_project["name"] == "My first DNA project"

    list_response = client.get("/projects", headers=headers)
    assert list_response.status_code == 200
    projects = list_response.json()
    assert len(projects) == 1
    assert projects[0]["id"] == project_id

    read_response = client.get(f"/projects/{project_id}", headers=headers)
    assert read_response.status_code == 200
    project_data = read_response.json()
    assert project_data["name"] == "My first DNA project"


def test_update_and_delete_project():
    headers = get_auth_headers()

    create_response = create_project(headers)
    project_id = create_response.json()["id"]

    update_response = client.put(
        f"/projects/{project_id}",
        json={
            "name": "Updated DNA project",
            "description": "Updated description",
        },
        headers=headers,
    )

    assert update_response.status_code == 200
    updated_data = update_response.json()
    assert updated_data["name"] == "Updated DNA project"
    assert updated_data["description"] == "Updated description"

    delete_response = client.delete(f"/projects/{project_id}", headers=headers)
    assert delete_response.status_code == 200
    assert delete_response.json()["message"] == "Project deleted"

    read_response = client.get(f"/projects/{project_id}", headers=headers)
    assert read_response.status_code == 404


def test_create_list_and_read_sequence():
    headers = get_auth_headers()

    project_response = create_project(headers)
    project_id = project_response.json()["id"]

    create_seq_response = create_sequence(headers, project_id)
    assert create_seq_response.status_code == 200

    created_sequence = create_seq_response.json()
    sequence_id = created_sequence["id"]
    assert created_sequence["sequence"] == "ATGCCGTA"

    list_response = client.get("/sequences", headers=headers)
    assert list_response.status_code == 200
    sequences = list_response.json()
    assert len(sequences) == 1
    assert sequences[0]["id"] == sequence_id

    read_response = client.get(f"/sequences/{sequence_id}", headers=headers)
    assert read_response.status_code == 200
    sequence_data = read_response.json()
    assert sequence_data["sequence"] == "ATGCCGTA"


def test_analyze_sequence():
    headers = get_auth_headers()

    project_response = create_project(headers)
    project_id = project_response.json()["id"]

    create_seq_response = create_sequence(headers, project_id, "ATGCCGTA")
    sequence_id = create_seq_response.json()["id"]

    analyze_response = client.post(
        f"/sequences/{sequence_id}/analyze",
        headers=headers,
    )

    assert analyze_response.status_code == 200
    analysis = analyze_response.json()
    assert analysis["cleaned_sequence"] == "ATGCCGTA"
    assert analysis["length"] == 8
    assert analysis["gc_content"] == 50.0
    assert analysis["complement"] == "TACGGCAT"
    assert analysis["reverse_complement"] == "TACGGCAT"
    assert analysis["rna_transcript"] == "AUGCCGUA"


def test_invalid_sequence_rejected():
    headers = get_auth_headers()

    project_response = create_project(headers)
    project_id = project_response.json()["id"]

    bad_sequence_response = create_sequence(headers, project_id, "ATGXB")

    assert bad_sequence_response.status_code == 400
    assert bad_sequence_response.json()["detail"] == "Sequence must contain only A, T, G, C"

