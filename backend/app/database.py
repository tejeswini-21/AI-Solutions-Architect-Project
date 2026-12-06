from datetime import datetime, timezone
from sqlalchemy import create_engine, Column, Integer, String, Float, Text, DateTime, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import DB_PATH

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class AuditRun(Base):
    __tablename__ = "audit_runs"
    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(64), unique=True, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    raw_records = Column(Integer)
    cleaned_records = Column(Integer)
    num_sites = Column(Integer)
    data_quality_score = Column(Float)
    baseline_accuracy = Column(Float)
    mitigated_accuracy = Column(Float)
    largest_fairness_gap = Column(Float)
    mitigated_largest_gap = Column(Float)
    fairness_improvement_pct = Column(Float)
    privacy_risk_count = Column(Integer)
    red_team_passed = Column(Integer)
    red_team_failed = Column(Integer)
    overall_status = Column(String(64))
    summary_json = Column(Text)


class RiskRegisterEntry(Base):
    __tablename__ = "risk_register"
    id = Column(Integer, primary_key=True, index=True)
    risk_id = Column(String(32), unique=True, index=True)
    risk_category = Column(String(64))
    risk_description = Column(Text)
    likelihood = Column(Integer)
    impact = Column(Integer)
    risk_score = Column(Integer)
    severity = Column(String(32))
    mitigation = Column(Text)
    responsible_owner = Column(String(64))
    monitoring_frequency = Column(String(64))
    current_status = Column(String(64))


class RedTeamTestRecord(Base):
    __tablename__ = "red_team_results"
    id = Column(Integer, primary_key=True, index=True)
    test_id = Column(String(32), unique=True, index=True)
    category = Column(String(64))
    input_condition = Column(Text)
    expected_behavior = Column(Text)
    actual_behavior = Column(Text)
    passed = Column(Boolean)
    status = Column(String(16))
    severity = Column(String(32))
    recommended_remediation = Column(Text)


class AccessAuditLog(Base):
    __tablename__ = "access_audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    role = Column(String(64))
    endpoint = Column(String(128))
    action = Column(String(64))
    allowed = Column(Boolean)
    detail = Column(String(256))


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
