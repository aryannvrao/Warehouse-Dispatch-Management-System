import os
import secrets
from pathlib import Path
from datetime import datetime, timedelta, timezone
from sqlalchemy import Integer, String, Float, Column, DateTime, create_engine
from sqlalchemy.orm import Session, declarative_base
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

DB_PATH = os.getenv("WAREHOUSE_DB") or Path(__file__).resolve().with_name("warehouse.db")
engine = create_engine(f"sqlite:///{DB_PATH}")
Base = declarative_base()

ACCESS_TOKEN_EXPIRY = 60
REFRESH_TOKEN_EXPIRY = 7
# Signs the login tokens. Set WAREHOUSE_SECRET_KEY to keep people logged in across restarts;
# without it, a new random key is made each time the server starts.
SECRET_KEY = os.getenv("WAREHOUSE_SECRET_KEY") or secrets.token_urlsafe(32)
ALGORITHM = "HS256"

ph = PasswordHasher()


class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, nullable=False)
    password = Column(String, nullable=False)
    role = Column(String, default="staff")


class Package(Base):
    __tablename__ = "packages"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    destination = Column(String, nullable=False)
    weight = Column(Float, nullable=False)
    arrival_date = Column(DateTime, default=datetime.now)
    status = Column(String, default="received")


class DispatchBatch(Base):
    __tablename__ = "dispatch_batches"

    id = Column(Integer, primary_key=True)
    destination = Column(String, nullable=False)
    vehicle = Column(String, nullable=False)
    status = Column(String, default="pending")


Base.metadata.create_all(engine)


def init_sample_data():
    session = Session(engine)

    if session.query(DispatchBatch).count() == 0:
        b1 = DispatchBatch(destination="New York", vehicle="Truck-A", status="pending")
        b2 = DispatchBatch(destination="Chicago", vehicle="Van-B", status="dispatched")
        session.add_all([b1, b2])
        session.commit()

    # The first admin comes from the environment, so no password lives in the code.
    admin_username = os.getenv("WAREHOUSE_ADMIN_USERNAME")
    admin_password = os.getenv("WAREHOUSE_ADMIN_PASSWORD")
    if admin_username and admin_password and not session.query(User).filter_by(username=admin_username).first():
        session.add(User(username=admin_username, password=ph.hash(admin_password), role="admin"))
        session.commit()

    session.close()


init_sample_data()


def create_token(username: str, role: str = "staff", token_type: str = "access"):
    if token_type == "access":
        payload = {
            "username": username,
            "role": role,
            "type": "access",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRY),
        }
    else:
        payload = {
            "username": username,
            "role": role,
            "type": "refresh",
            "exp": datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRY),
        }
    return jwt.encode(payload=payload, key=SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str, token_type: str = "access"):
    if not token:
        return False
    try:
        payload = jwt.decode(jwt=token, key=SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != token_type:
            return False
        return {
            "username": payload.get("username"),
            "role": payload.get("role", "staff"),
        }
    except Exception:
        return False


def register_user(username: str, password: str):
    """New accounts are always staff. The only admin is the one set in the environment."""
    session = Session(engine)
    user_exists = session.query(User).filter_by(username=username).first()
    if user_exists:
        session.close()
        return False

    new_user = User(
        username=username,
        password=ph.hash(password),
        role="staff",
    )
    session.add(new_user)
    session.commit()
    session.close()
    return True


def login(username: str, password: str):
    session = Session(engine)
    user = session.query(User).filter_by(username=username).first()
    session.close()
    if not user:
        return None

    try:
        if ph.verify(user.password, password):
            access_token = create_token(username=user.username, role=user.role, token_type="access")
            refresh_token = create_token(username=user.username, role=user.role, token_type="refresh")
            return {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "token": access_token,
                "username": user.username,
                "role": user.role,
            }
    except VerifyMismatchError:
        return None
    return None


def add_package(name, destination, weight, arrival_date=None, status="received"):
    session = Session(engine)
    if arrival_date:
        try:
            parsed_date = datetime.fromisoformat(arrival_date)
        except Exception:
            parsed_date = datetime.now()
    else:
        parsed_date = datetime.now()

    package = Package(
        name=name,
        destination=destination,
        weight=float(weight),
        arrival_date=parsed_date,
        status=status,
    )
    session.add(package)
    session.commit()
    response = {
        "id": package.id,
        "name": package.name,
        "destination": package.destination,
        "weight": package.weight,
        "arrival_date": str(package.arrival_date),
        "status": package.status,
    }
    session.close()
    return response


def get_package(id: int):
    session = Session(engine)
    package = session.get(Package, id)
    if not package:
        session.close()
        return None
    response = {
        "id": package.id,
        "name": package.name,
        "destination": package.destination,
        "weight": package.weight,
        "arrival_date": str(package.arrival_date),
        "status": package.status,
    }
    session.close()
    return response


def update_package(id: int, name=None, destination=None, weight=None, status=None):
    session = Session(engine)
    package = session.get(Package, id)
    if not package:
        session.close()
        return None
    if name is not None:
        package.name = name
    if destination is not None:
        package.destination = destination
    if weight is not None:
        package.weight = float(weight)
    if status is not None:
        package.status = status
    session.commit()
    response = {
        "id": package.id,
        "name": package.name,
        "destination": package.destination,
        "weight": package.weight,
        "arrival_date": str(package.arrival_date),
        "status": package.status,
    }
    session.close()
    return response


def delete_package(id: int):
    session = Session(engine)
    package = session.get(Package, id)
    if not package:
        session.close()
        return "not_found"
    if package.status.lower() == "dispatched":
        session.close()
        return "dispatched"
    session.delete(package)
    session.commit()
    session.close()
    return "success"


def get_all_packages(destination=None, status=None, arrival_date=None):
    session = Session(engine)
    packages = session.query(Package).all()
    response = []
    for package in packages:
        if destination and destination.lower() not in package.destination.lower():
            continue
        if status and package.status.lower() != status.lower():
            continue
        if arrival_date and arrival_date not in str(package.arrival_date):
            continue
        response.append({
            "id": package.id,
            "name": package.name,
            "destination": package.destination,
            "weight": package.weight,
            "arrival_date": str(package.arrival_date),
            "status": package.status,
        })
    session.close()
    return response


def get_dispatch_batches(destination=None, vehicle=None, status=None):
    session = Session(engine)
    batches = session.query(DispatchBatch).all()
    response = []
    for batch in batches:
        if destination and destination.lower() not in batch.destination.lower():
            continue
        if vehicle and vehicle.lower() not in batch.vehicle.lower():
            continue
        if status and batch.status.lower() != status.lower():
            continue
        response.append({
            "id": batch.id,
            "destination": batch.destination,
            "vehicle": batch.vehicle,
            "status": batch.status,
        })
    session.close()
    return response


def get_summary():
    session = Session(engine)
    packages = session.query(Package).all()

    total_received = 0
    total_pending = 0
    total_dispatched = 0
    destination_counts = {}

    for package in packages:
        if package.status == "received":
            total_received += 1
        elif package.status == "pending":
            total_pending += 1
        elif package.status == "dispatched":
            total_dispatched += 1

        dest = package.destination
        destination_counts[dest] = destination_counts.get(dest, 0) + 1

    session.close()
    return {
        "total_packages": len(packages),
        "total_received": total_received,
        "total_pending": total_pending,
        "total_dispatched": total_dispatched,
        "destination_counts": destination_counts,
    }


def add_dispatch_batch(destination: str, vehicle: str, status: str = "pending", package_ids: list[int] = None):
    session = Session(engine)
    batch = DispatchBatch(
        destination=destination,
        vehicle=vehicle,
        status=status,
    )
    session.add(batch)
    session.commit()

    assigned_packages = []
    if package_ids:
        for pkg_id in package_ids:
            pkg = session.get(Package, pkg_id)
            if pkg:
                pkg.status = "dispatched" if status.lower() == "dispatched" else "pending"
                assigned_packages.append(pkg.id)
        session.commit()

    response = {
        "id": batch.id,
        "destination": batch.destination,
        "vehicle": batch.vehicle,
        "status": batch.status,
        "assigned_package_ids": assigned_packages,
    }
    session.close()
    return response
