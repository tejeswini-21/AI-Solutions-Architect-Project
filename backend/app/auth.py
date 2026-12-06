from fastapi import Header, HTTPException, Depends
from sqlalchemy.orm import Session
from app.config import ROLES
from app.database import get_db, AccessAuditLog


def log_access(db: Session, role: str, endpoint: str, action: str, allowed: bool, detail: str = ""):
    entry = AccessAuditLog(
        role=role,
        endpoint=endpoint,
        action=action,
        allowed=allowed,
        detail=detail,
    )
    db.add(entry)
    db.commit()


def require_permission(permission: str, endpoint_name: str):
    def dependency(
        x_user_role: str = Header(default="auditor"),
        db: Session = Depends(get_db),
    ):
        role_key = x_user_role.lower().strip()
        if role_key not in ROLES:
            log_access(db, role_key, endpoint_name, permission, False, "Unknown role rejected")
            raise HTTPException(status_code=403, detail=f"Access denied: unrecognized role '{x_user_role}'")
        perms = ROLES[role_key]["permissions"]
        if permission not in perms and "read_all" not in perms and permission.startswith("read_"):
            log_access(db, role_key, endpoint_name, permission, False, "Insufficient read permissions")
            raise HTTPException(status_code=403, detail=f"Role '{ROLES[role_key]['name']}' lacks permission '{permission}'")
        if not permission.startswith("read_") and permission not in perms:
            log_access(db, role_key, endpoint_name, permission, False, f"Action '{permission}' restricted for role '{role_key}'")
            raise HTTPException(status_code=403, detail=f"Role '{ROLES[role_key]['name']}' is not authorized to perform '{permission}'")
        log_access(db, role_key, endpoint_name, permission, True, "Authorized")
        return {"role": role_key, "role_name": ROLES[role_key]["name"], "permissions": perms}

    return dependency
