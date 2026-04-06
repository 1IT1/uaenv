from flask import Flask, render_template, jsonify, request, redirect, url_for, session, send_file, flash, g
import io, json, random, sqlite3, socket, sys, threading, traceback, webbrowser
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from functools import wraps
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
from reportlab.lib import colors

app = Flask(__name__)
app.secret_key = "cncs-v11-demo-secret"


def get_base_dir():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def get_writable_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = get_base_dir()
WRITABLE_DIR = get_writable_dir()
DATA_FILE = BASE_DIR / "data" / "demo_data.json"
DB_FILE = WRITABLE_DIR / "cncs.db"
LOG_FILE = WRITABLE_DIR / "cncs_runtime.log"

BRANDING = {
    "system_name": "CNCS Naval Command System",
    "system_version": "V11 Professional Control Edition",
    "brand_owner": "Humaid Alkaabi",
    "brand_mark": "CNCS",
    "organization": "Naval Project Presentation Suite",
    "vessel_label": "P252",
    "pdf_classification": "OFFICIAL DEMO / PRESENTATION COPY",
    "security_note": "Role-based access active",
}

DEFAULT_SETTINGS = {
    "system_name": BRANDING["system_name"],
    "system_version": BRANDING["system_version"],
    "brand_owner": BRANDING["brand_owner"],
    "brand_mark": BRANDING["brand_mark"],
    "organization": BRANDING["organization"],
    "vessel_label": BRANDING["vessel_label"],
    "pdf_classification": BRANDING["pdf_classification"],
    "security_note": BRANDING["security_note"],
    "login_notice": "Command-grade offline presentation suite with role login, live alerts, simulation mode, crew readiness, official PDF export, and tactical map playback.",
    "command_motto": "Integrated command picture for bridge, CIC, engineering, communications, and weapon sections.",
    "map_sector_label": "Grid ALPHA-2",
    "accent_color": "#3ce8ff",
    "accent_color_2": "#68ffaf",
    "danger_color": "#ff6288",
    "theme_mode": "navy",
    "feature_simulation": "on",
    "feature_radar": "on",
    "feature_alert_sounds": "on",
    "feature_live_alerts": "on",
    "feature_pdf": "on",
}

SECTION_META = {
    "bridge": {"title": "Bridge", "icon": "🗼"},
    "communications": {"title": "Communications", "icon": "📡"},
    "engineering": {"title": "Engineering", "icon": "⚙️"},
    "gun": {"title": "Gun System", "icon": "🔫"},
    "cic": {"title": "CIC", "icon": "🧠"},
    "missile": {"title": "Missile", "icon": "🚀"},
}
ALL_ACTIONS = [
    "view_all",
    "create_alert",
    "create_report",
    "toggle_emergency",
    "export_pdf",
    "manage_roles",
    "view_audit",
    "acknowledge_alert",
    "resolve_alert",
]

DEFAULT_ROLE_CONFIG = {
    "Commander": {
        "sections": list(SECTION_META.keys()),
        "actions": ALL_ACTIONS,
        "description": "Full command authority across all sections.",
    },
    "Executive Officer": {
        "sections": list(SECTION_META.keys()),
        "actions": ["view_all", "create_alert", "create_report", "export_pdf", "view_audit", "acknowledge_alert", "resolve_alert"],
        "description": "Second-in-command with cross-section oversight.",
    },
    "Duty Officer": {
        "sections": ["bridge", "communications", "engineering", "cic"],
        "actions": ["create_alert", "create_report", "export_pdf", "view_audit", "acknowledge_alert"],
        "description": "Duty watch coordination and incident supervision.",
    },
    "Bridge Officer": {
        "sections": ["bridge", "communications", "cic"],
        "actions": ["create_alert", "create_report", "export_pdf", "acknowledge_alert"],
        "description": "Officer-level access for bridge operations and coordination.",
    },
    "Bridge Watch": {
        "sections": ["bridge"],
        "actions": ["create_report", "export_pdf"],
        "description": "Read/write only for bridge logs and reports.",
    },
    "Communications Chief": {
        "sections": ["communications", "bridge", "cic"],
        "actions": ["create_alert", "create_report", "export_pdf", "acknowledge_alert"],
        "description": "Controls communications alerts and signal verification.",
    },
    "Signals Operator": {
        "sections": ["communications"],
        "actions": ["create_report", "export_pdf"],
        "description": "Operator access limited to communications reports.",
    },
    "Chief Engineer": {
        "sections": ["engineering", "communications"],
        "actions": ["create_alert", "create_report", "export_pdf", "acknowledge_alert"],
        "description": "Engineering lead with fault escalation authority.",
    },
    "Engineering Watch": {
        "sections": ["engineering"],
        "actions": ["create_report", "export_pdf"],
        "description": "Engineering monitoring and reporting only.",
    },
    "CIC Supervisor": {
        "sections": ["cic", "bridge", "communications", "gun", "missile"],
        "actions": ["create_alert", "create_report", "export_pdf", "view_audit", "acknowledge_alert"],
        "description": "Threat monitoring and tactical coordination authority.",
    },
    "CIC Operator": {
        "sections": ["cic"],
        "actions": ["create_report", "export_pdf"],
        "description": "Track monitoring and CIC reporting.",
    },
    "Weapons Officer": {
        "sections": ["gun", "missile", "cic"],
        "actions": ["create_alert", "create_report", "export_pdf", "acknowledge_alert"],
        "description": "Weapons oversight and escalation authority.",
    },
    "Weapons Operator": {
        "sections": ["gun", "missile"],
        "actions": ["create_report", "export_pdf"],
        "description": "Operator access limited to weapon-system records.",
    },
    "Observer": {
        "sections": list(SECTION_META.keys()),
        "actions": ["export_pdf"],
        "description": "Read-only demonstration account.",
    },
}

DEFAULT_USERS = {
    "commander": {"password": "P252", "role": "Commander", "display_name": "Command Duty Officer"},
    "xo": {"password": "P252", "role": "Executive Officer", "display_name": "Executive Officer"},
    "duty": {"password": "P252", "role": "Duty Officer", "display_name": "Duty Officer"},
    "bridge": {"password": "P252", "role": "Bridge Officer", "display_name": "Bridge Control Officer"},
    "bridgewatch": {"password": "P252", "role": "Bridge Watch", "display_name": "Bridge Watch Keeper"},
    "comms": {"password": "P252", "role": "Communications Chief", "display_name": "Signals Chief"},
    "signals": {"password": "P252", "role": "Signals Operator", "display_name": "Signals Operator"},
    "chiefeng": {"password": "P252", "role": "Chief Engineer", "display_name": "Chief Engineer"},
    "engineer": {"password": "P252", "role": "Engineering Watch", "display_name": "Engineering Watch"},
    "cicsup": {"password": "P252", "role": "CIC Supervisor", "display_name": "CIC Supervisor"},
    "cic": {"password": "P252", "role": "CIC Operator", "display_name": "CIC Console"},
    "weaponso": {"password": "P252", "role": "Weapons Officer", "display_name": "Weapons Officer"},
    "weapons": {"password": "P252", "role": "Weapons Operator", "display_name": "Weapons Operator"},
    "observer": {"password": "P252", "role": "Observer", "display_name": "Observer / Demo Viewer"},
}

SIMULATION_SCENARIOS = {
    "standby": {
        "label": "Standby",
        "message": "Simulation cleared. Systems returned to patrol baseline.",
    },
    "combat": {
        "label": "Combat Intercept",
        "message": "Multiple hostile surface contacts approaching from the north-east sector.",
    },
    "engine": {
        "label": "Engine Failure",
        "message": "Engine temperature rising and generator load redistribution in progress.",
    },
    "jam": {
        "label": "Signal Jamming",
        "message": "Wideband communications interference detected. Switching to backup discipline.",
    },
    "boarding": {
        "label": "Boarding / Security",
        "message": "Suspicious close-range craft detected near the starboard approach.",
    },
}

WATCH_STATE_CONFIG = {
    "1": {"label": "State 1 / Emergency Readiness", "code": "STATE 1", "description": "Full emergency readiness. All hands to stations.", "shift_names": ["ALL HANDS"], "hours": "All crew at stations"},
    "2": {"label": "State 2 / Two Watches", "code": "STATE 2", "description": "Six hours on, six hours off. Half the crew on watch, half resting.", "shift_names": ["ALPHA", "BRAVO"], "hours": "6h on / 6h off"},
    "3": {"label": "State 3 / Three Watches", "code": "STATE 3", "description": "Three rotating watches of four hours each.", "shift_names": ["ALPHA", "BRAVO", "CHARLIE"], "hours": "4h per watch"},
}

SECTION_REQUIREMENTS = {
    "bridge": {"critical": True, "state1": 2, "state2": 1, "state3": 1},
    "communications": {"critical": True, "state1": 2, "state2": 1, "state3": 1},
    "engineering": {"critical": True, "state1": 2, "state2": 1, "state3": 1},
    "cic": {"critical": True, "state1": 2, "state2": 1, "state3": 1},
    "gun": {"critical": True, "state1": 2, "state2": 1, "state3": 1},
    "missile": {"critical": True, "state1": 2, "state2": 1, "state3": 1},
}

RANK_ORDER = {
    "Commander": 100, "Captain": 95, "XO": 92, "Lt. Commander": 90, "Lt.": 85,
    "Chief": 70, "CPO": 68, "PO": 64, "LS": 58, "AB": 50, "Operator": 45,
}

DEFAULT_CLEAN_REQUIREMENTS = """Flask==3.0.3
reportlab==4.2.2
waitress==3.0.0
pyinstaller==6.12.0
setuptools==80.9.0
altgraph==0.17.4
pywin32-ctypes==0.2.3
"""



def get_simulation_state():
    scenario = session.get("simulation_scenario", "standby")
    if scenario not in SIMULATION_SCENARIOS:
        scenario = "standby"
    return {
        "enabled": bool(session.get("simulation_enabled", False)) and scenario != "standby",
        "scenario": scenario,
        "label": SIMULATION_SCENARIOS[scenario]["label"],
        "message": SIMULATION_SCENARIOS[scenario]["message"],
    }


def apply_simulation(data):
    sim = get_simulation_state()
    data["simulation"] = sim
    if not sim["enabled"]:
        return data

    scenario = sim["scenario"]
    tactical = data.setdefault("tactical_map", {"range_nm": 6, "grid_label": "SECTOR GRID", "contacts": []})
    alerts = data.setdefault("alerts", [])
    sections = data.setdefault("sections", {})
    summary = data.setdefault("summary", {})

    if scenario == "combat":
        tactical["grid_label"] = "RED INTERCEPT BOX"
        tactical["range_nm"] = 8
        tactical["contacts"] = [
            {"id": "H-21", "bearing": 28, "distance_nm": 2.1, "type": "Hostile Fast Surface", "threat": "critical", "speed_kt": 38, "heading": 214},
            {"id": "H-24", "bearing": 44, "distance_nm": 3.4, "type": "Unknown Surface", "threat": "warning", "speed_kt": 24, "heading": 228},
            {"id": "F-12", "bearing": 300, "distance_nm": 1.4, "type": "Friendly Patrol", "threat": "normal", "speed_kt": 14, "heading": 90},
            {"id": "A-09", "bearing": 104, "distance_nm": 5.2, "type": "Air Contact", "threat": "critical", "speed_kt": 120, "heading": 260},
        ]
        sections["cic"]["status"] = "ENGAGED"
        sections["gun"]["status"] = "READY"
        sections["missile"]["status"] = "READY"
        sections["gun"]["mode"] = "Auto-Track"
        sections["missile"]["operational_state"] = "Armed / CIC Authority"
        alerts[:0] = [
            {"source": "CIC", "message": "Simulation: hostile contact group entered intercept box", "severity": "critical", "created_at": data["timestamp"], "status": "open"},
            {"source": "Gun", "message": "Simulation: weapon tracking channel aligned to hostile vector", "severity": "warning", "created_at": data["timestamp"], "status": "open"},
        ]
        summary["mission_mode"] = "COMBAT"
        summary["threat_level"] = "HIGH"
        summary["system_state"] = "ENGAGED"
    elif scenario == "engine":
        sections["engineering"]["status"] = "CRITICAL"
        sections["engineering"]["fuel"] = max(18, sections["engineering"].get("fuel", 60) - 22)
        sections["engineering"]["fresh_water"] = max(32, sections["engineering"].get("fresh_water", 60) - 10)
        sections["engineering"]["engine_temp"] = max(103, sections["engineering"].get("engine_temp", 88) + 16)
        sections["engineering"]["engine_status"] = "Overheat / Reduce Load"
        sections["engineering"]["generator_status"] = "Load Transfer Active"
        sections["bridge"]["navigation_status"] = "Course Stable / Speed Reduction Recommended"
        alerts[:0] = [
            {"source": "Engineering", "message": "Simulation: engine room overheat, generator load transfer active", "severity": "critical", "created_at": data["timestamp"], "status": "open"},
            {"source": "Bridge", "message": "Simulation: recommend immediate speed reduction by 15%", "severity": "warning", "created_at": data["timestamp"], "status": "open"},
        ]
        summary["mission_mode"] = "DAMAGE CONTROL"
        summary["threat_level"] = "HIGH"
        summary["system_state"] = "CRITICAL"
    elif scenario == "jam":
        sections["communications"]["status"] = "JAMMED"
        sections["communications"]["signal"] = 19
        for d in sections["communications"].get("devices", []):
            if d["name"] == "LoRa Node":
                d["state"] = "Fallback"
                d["signal"] = 71
            else:
                d["state"] = "Weak"
                d["signal"] = max(8, d.get("signal", 50) - 45)
        sections["communications"]["important_messages"] = [
            {"time": data["timestamp"][-8:], "message": "Simulation: broadband jamming detected on primary channels", "severity": "Critical"},
            {"time": data["timestamp"][-8:], "message": "Simulation: backup LoRa discipline established", "severity": "Warning"},
        ]
        alerts[:0] = [
            {"source": "Communications", "message": "Simulation: communications jam detected, backup discipline engaged", "severity": "critical", "created_at": data["timestamp"], "status": "open"},
            {"source": "CIC", "message": "Simulation: radar track relay delayed due to signal degradation", "severity": "warning", "created_at": data["timestamp"], "status": "open"},
        ]
        summary["mission_mode"] = "EMCON"
        summary["threat_level"] = "HIGH"
        summary["system_state"] = "DEGRADED"
    elif scenario == "boarding":
        tactical["grid_label"] = "INNER SECURITY RING"
        tactical["range_nm"] = 3
        tactical["contacts"] = [
            {"id": "B-01", "bearing": 140, "distance_nm": 0.7, "type": "Small Craft", "threat": "critical", "speed_kt": 9, "heading": 300},
            {"id": "B-02", "bearing": 154, "distance_nm": 1.1, "type": "Support Craft", "threat": "warning", "speed_kt": 11, "heading": 285},
            {"id": "F-12", "bearing": 320, "distance_nm": 1.6, "type": "Friendly Patrol", "threat": "normal", "speed_kt": 10, "heading": 85},
        ]
        sections["bridge"]["status"] = "SECURITY"
        sections["cic"]["status"] = "TRACKING"
        sections["gun"]["status"] = "STANDBY"
        alerts[:0] = [
            {"source": "Bridge", "message": "Simulation: suspicious craft entered starboard close-approach ring", "severity": "critical", "created_at": data["timestamp"], "status": "open"},
            {"source": "Crew", "message": "Simulation: security team to readiness stations", "severity": "warning", "created_at": data["timestamp"], "status": "open"},
        ]
        summary["mission_mode"] = "SECURITY"
        summary["threat_level"] = "HIGH"
        summary["system_state"] = "SECURITY"

    return data


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_FILE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def seed_roles_and_users(db):
    if db.execute("SELECT COUNT(*) FROM roles").fetchone()[0] == 0:
        for role_name, cfg in DEFAULT_ROLE_CONFIG.items():
            db.execute("INSERT INTO roles(name, description) VALUES(?,?)", (role_name, cfg.get("description", "")))
            for sec in cfg.get("sections", []):
                db.execute("INSERT INTO role_sections(role_name, section_name) VALUES(?,?)", (role_name, sec))
            for action in cfg.get("actions", []):
                db.execute("INSERT INTO role_actions(role_name, action_name) VALUES(?,?)", (role_name, action))
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        for username, user in DEFAULT_USERS.items():
            db.execute(
                "INSERT INTO users(username, password, role_name, display_name, is_active) VALUES(?,?,?,?,1)",
                (username, user["password"], user["role"], user["display_name"]),
            )


def init_db():
    db = sqlite3.connect(DB_FILE)
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            severity TEXT NOT NULL,
            message TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT DEFAULT 'open',
            acknowledged_by TEXT,
            acknowledged_at TEXT
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            section_name TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            status TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS roles (
            name TEXT PRIMARY KEY,
            description TEXT DEFAULT ''
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS role_sections (
            role_name TEXT NOT NULL,
            section_name TEXT NOT NULL,
            PRIMARY KEY(role_name, section_name)
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS role_actions (
            role_name TEXT NOT NULL,
            action_name TEXT NOT NULL,
            PRIMARY KEY(role_name, action_name)
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL,
            role_name TEXT NOT NULL,
            display_name TEXT NOT NULL,
            is_active INTEGER DEFAULT 1
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )

    seed_roles_and_users(db)
    for k, v in DEFAULT_SETTINGS.items():
        db.execute("INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)", (k, str(v)))
    db.execute("INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)", ("watch_state", "2"))

    count = db.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
    if count == 0:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for alert in data["alerts"]:
            db.execute(
                "INSERT INTO alerts(source,severity,message,created_by,created_at,status) VALUES(?,?,?,?,?,?)",
                (alert["source"], alert["severity"], alert["message"], "system", now, "open"),
            )
        for section_name, section in data["sections"].items():
            for item in section.get("reports", []):
                db.execute(
                    "INSERT INTO reports(section_name,title,content,status,created_by,created_at) VALUES(?,?,?,?,?,?)",
                    (section_name, f"{section_name.title()} report", item.get("text", "Operational report"), item.get("state", "Open"), "system", now),
                )
            if section_name == "bridge":
                for item in section.get("observation_reports", []):
                    db.execute(
                        "INSERT INTO reports(section_name,title,content,status,created_by,created_at) VALUES(?,?,?,?,?,?)",
                        ("bridge", "Observation report", item.get("report", ""), item.get("risk", "Open"), "system", now),
                    )
            if section_name == "cic":
                for item in section.get("tracks", []):
                    db.execute(
                        "INSERT INTO reports(section_name,title,content,status,created_by,created_at) VALUES(?,?,?,?,?,?)",
                        ("cic", f"Track {item.get('id','')}", f"{item.get('type','')} at {item.get('range','')}", item.get("status", "Open"), "system", now),
                    )
    db.commit()
    db.close()


def write_audit(actor, action, details):
    db = get_db()
    db.execute(
        "INSERT INTO audit_log(actor, action, details, created_at) VALUES(?,?,?,?)",
        (actor, action, details, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    db.commit()


def get_role_config_map():
    db = get_db()
    roles = {}
    for row in db.execute("SELECT * FROM roles ORDER BY name").fetchall():
        role_name = row["name"]
        sections = [r[0] for r in db.execute("SELECT section_name FROM role_sections WHERE role_name=? ORDER BY section_name", (role_name,)).fetchall()]
        actions = [r[0] for r in db.execute("SELECT action_name FROM role_actions WHERE role_name=? ORDER BY action_name", (role_name,)).fetchall()]
        roles[role_name] = {
            "sections": sections,
            "actions": actions,
            "description": row["description"] or "",
        }
    return roles


def get_settings_map():
    if not DB_FILE.exists():
        return DEFAULT_SETTINGS.copy()
    db = get_db()
    settings = DEFAULT_SETTINGS.copy()
    for row in db.execute("SELECT key, value FROM settings").fetchall():
        settings[row["key"]] = row["value"]
    return settings


def get_branding():
    settings = get_settings_map()
    branding = BRANDING.copy()
    for key in ["system_name", "system_version", "brand_owner", "brand_mark", "organization", "vessel_label", "pdf_classification", "security_note"]:
        branding[key] = settings.get(key, branding.get(key))
    return branding


def feature_enabled(name, default=True):
    settings = get_settings_map()
    return str(settings.get(name, "on" if default else "off")).lower() == "on"


def get_users_map(include_inactive=True):
    db = get_db()
    q = "SELECT * FROM users"
    if not include_inactive:
        q += " WHERE is_active = 1"
    q += " ORDER BY username"
    users = {}
    for row in db.execute(q).fetchall():
        users[row["username"]] = {
            "password": row["password"],
            "role": row["role_name"],
            "display_name": row["display_name"],
            "is_active": bool(row["is_active"]),
        }
    return users


def current_user():
    username = session.get("username")
    if not username:
        return None
    users = get_users_map(include_inactive=False)
    user = users.get(username)
    if not user:
        return None
    role_config = get_role_config_map()
    role = user["role"]
    if role not in role_config:
        return None
    return {
        "username": username,
        "display_name": user["display_name"],
        "role": role,
        "sections": role_config[role]["sections"],
        "actions": role_config[role]["actions"],
        "description": role_config[role].get("description", ""),
    }


def can(action):
    user = current_user()
    return bool(user and action in user["actions"])


def can_access(section_name):
    user = current_user()
    return bool(user and (section_name in user["sections"] or "view_all" in user["actions"]))


def allowed_alert_sources():
    user = current_user()
    if not user:
        return []
    if "view_all" in user["actions"]:
        return ["Command"] + [SECTION_META[s]["title"] for s in SECTION_META]
    return [SECTION_META[s]["title"] for s in user["sections"]]


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


@app.context_processor
def inject_globals():
    settings = get_settings_map() if DB_FILE.exists() else DEFAULT_SETTINGS.copy()
    return {
        "current_user": current_user(),
        "section_meta": SECTION_META,
        "emergency_mode": session.get("emergency_mode", False),
        "can": can,
        "branding": get_branding(),
        "settings": settings,
        "role_config": get_role_config_map() if DB_FILE.exists() else DEFAULT_ROLE_CONFIG,
        "allowed_alert_sources": allowed_alert_sources(),
    }


def fetch_alerts(limit=None, severity=None):
    db = get_db()
    q = "SELECT * FROM alerts"
    params = []
    if severity and severity != "all":
        q += " WHERE severity = ?"
        params.append(severity)
    q += " ORDER BY id DESC"
    if limit:
        q += f" LIMIT {int(limit)}"
    return db.execute(q, params).fetchall()


def fetch_reports(section_name=None, limit=None):
    db = get_db()
    q = "SELECT * FROM reports"
    params = []
    if section_name:
        q += " WHERE section_name = ?"
        params.append(section_name)
    q += " ORDER BY id DESC"
    if limit:
        q += f" LIMIT {int(limit)}"
    return db.execute(q, params).fetchall()


def fetch_audit(limit=20):
    db = get_db()
    return db.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()



def roster_file():
    return WRITABLE_DIR / "crew_roster.json"


def normalize_skill(value):
    value = (value or "").strip().lower().replace("-", " ")
    aliases = {
        "bridge": "bridge", "navigation": "bridge", "nav": "bridge",
        "communications": "communications", "comms": "communications", "signals": "communications",
        "engineering": "engineering", "engine": "engineering", "engine room": "engineering",
        "gun": "gun", "weapons": "gun", "weapon": "gun",
        "cic": "cic", "ops": "cic", "combat": "cic",
        "missile": "missile", "missiles": "missile",
    }
    return aliases.get(value, value.replace(" ", "_"))


def normalize_secondary_skills(raw):
    if isinstance(raw, list):
        values = raw
    else:
        values = str(raw or "").replace(";", ",").split(",")
    cleaned = []
    for item in values:
        skill = normalize_skill(item)
        if skill in SECTION_META and skill not in cleaned:
            cleaned.append(skill)
    return cleaned


def load_roster(default_crew=None):
    rf = roster_file()
    if rf.exists():
        try:
            return json.loads(rf.read_text(encoding="utf-8"))
        except Exception:
            pass
    crew = []
    for row in (default_crew or []):
        section = normalize_skill(row.get("section", "")) or "bridge"
        crew.append({
            "id": row.get("id") or f"seed-{len(crew)+1}",
            "name": row.get("name", "Unknown"),
            "service_number": row.get("service_number", ""),
            "rank": row.get("rank", row.get("role", "Operator")),
            "role": row.get("role", "Operator"),
            "primary_section": section,
            "secondary_sections": normalize_secondary_skills(row.get("secondary_sections", [])),
            "skill_level": row.get("skill_level", "Primary"),
            "availability": row.get("availability", "Available"),
            "flexible": bool(row.get("flexible", True)),
            "can_lead": bool(row.get("can_lead", False)),
            "section": section,
            "shift": row.get("shift", "ALPHA"),
            "status": row.get("status", "Available"),
            "assignment_basis": row.get("assignment_basis", "Primary"),
        })
    return crew


def save_roster(crew):
    roster_file().write_text(json.dumps(crew, ensure_ascii=False, indent=2), encoding="utf-8")


def get_watch_state():
    db = get_db()
    state = db.execute("SELECT value FROM settings WHERE key='watch_state'").fetchone()
    state = state[0] if state and state[0] in WATCH_STATE_CONFIG else "2"
    return state, WATCH_STATE_CONFIG[state]


def set_watch_state_value(state):
    db = get_db()
    db.execute("REPLACE INTO settings(key, value) VALUES(?, ?)", ("watch_state", str(state)))
    db.commit()


def priority_tuple(member, target_section):
    primary = normalize_skill(member.get("primary_section")) == target_section
    secondary = target_section in normalize_secondary_skills(member.get("secondary_sections", []))
    level_weight = {"expert": 3, "advanced": 2, "primary": 2, "secondary": 1, "basic": 1}.get(str(member.get("skill_level", "Primary")).strip().lower(), 1)
    rank_weight = RANK_ORDER.get(str(member.get("rank", "")).strip(), 40)
    lead_weight = 2 if member.get("can_lead") else 0
    return (1 if primary else 0, 1 if secondary else 0, level_weight, lead_weight, rank_weight)


def auto_distribute_roster(crew, state):
    state_key = str(state)
    cfg = WATCH_STATE_CONFIG.get(state_key, WATCH_STATE_CONFIG["2"])
    shifts = list(cfg["shift_names"])
    available = [dict(c) for c in crew if str(c.get("availability", "Available")).lower() in {"available", "ready", "on watch"}]
    unavailable = [dict(c) for c in crew if c not in available]

    for idx, member in enumerate(available):
        member["section"] = normalize_skill(member.get("primary_section")) or "bridge"
        member["shift"] = shifts[0]
        member["status"] = "On Duty" if state_key == "1" else "Standby"
        member["assignment_basis"] = "Primary"
        member["watch_hours"] = cfg["hours"]
        member["slot_priority"] = idx
    for member in unavailable:
        member["section"] = normalize_skill(member.get("primary_section")) or "bridge"
        member["shift"] = "HOLD"
        member["status"] = member.get("availability", "Unavailable")
        member["assignment_basis"] = "Unavailable"
        member["watch_hours"] = cfg["hours"]

    shift_load = {s: defaultdict(int) for s in shifts}
    assigned_ids = set()
    gaps = []
    use_state_key = f"state{state_key}"

    if state_key == "1":
        for member in available:
            member["shift"] = "ALL HANDS"
            member["status"] = "On Duty"
            member["section"] = normalize_skill(member.get("primary_section")) or "bridge"
            member["assignment_basis"] = "Primary"
            assigned_ids.add(member["id"])
        total_needed = sum(meta.get(use_state_key, 1) for meta in SECTION_REQUIREMENTS.values())
        coverage = min(100, round((len(available) / max(1, total_needed)) * 100))
        summary = {
            "state": state_key,
            "label": cfg["label"],
            "hours": cfg["hours"],
            "readiness": coverage,
            "gaps": [],
            "by_shift": {"ALL HANDS": len(available)},
            "section_gaps": {},
            "assigned": len(available),
            "unavailable": len(unavailable),
        }
        return available + unavailable, summary

    for shift in shifts:
        for section, meta in SECTION_REQUIREMENTS.items():
            need = meta.get(use_state_key, 1)
            for _ in range(need):
                candidates = [m for m in available if m["id"] not in assigned_ids and (normalize_skill(m.get("primary_section")) == section or section in normalize_secondary_skills(m.get("secondary_sections", [])))]
                candidates.sort(key=lambda m: (priority_tuple(m, section), -sum(shift_load[shift].values())), reverse=True)
                pick = None
                if candidates:
                    candidates.sort(key=lambda m: (priority_tuple(m, section), -shift_load[shift][section], -sum(shift_load[shift].values())), reverse=True)
                    pick = candidates[0]
                if pick:
                    pick["shift"] = shift
                    pick["section"] = section
                    pick["status"] = "On Watch"
                    pick["assignment_basis"] = "Primary" if normalize_skill(pick.get("primary_section")) == section else "Secondary"
                    assigned_ids.add(pick["id"])
                    shift_load[shift][section] += 1
                else:
                    gaps.append({"shift": shift, "section": section, "basis": "Required", "message": f"{shift} missing {SECTION_META[section]['title']} watchkeeper"})

    remaining = [m for m in available if m["id"] not in assigned_ids]
    remaining.sort(key=lambda m: (RANK_ORDER.get(m.get("rank"), 40), len(normalize_secondary_skills(m.get("secondary_sections", [])))), reverse=True)
    for member in remaining:
        target_shift = min(shifts, key=lambda s: sum(shift_load[s].values()))
        target_section = normalize_skill(member.get("primary_section")) if normalize_skill(member.get("primary_section")) in SECTION_META else (normalize_secondary_skills(member.get("secondary_sections", []))[:1] or ["bridge"])[0]
        member["shift"] = target_shift
        member["section"] = target_section
        member["status"] = "On Watch"
        member["assignment_basis"] = "Primary" if normalize_skill(member.get("primary_section")) == target_section else "Secondary"
        assigned_ids.add(member["id"])
        shift_load[target_shift][target_section] += 1

    total_required = len(shifts) * sum(meta.get(use_state_key, 1) for meta in SECTION_REQUIREMENTS.values())
    total_assigned = sum(sum(v.values()) for v in shift_load.values())
    section_gaps = defaultdict(int)
    for gap in gaps:
        section_gaps[gap["section"]] += 1
    readiness = max(0, min(100, round((total_assigned / max(1, total_required)) * 100)))
    summary = {
        "state": state_key,
        "label": cfg["label"],
        "hours": cfg["hours"],
        "readiness": readiness,
        "gaps": gaps,
        "by_shift": {s: sum(shift_load[s].values()) for s in shifts},
        "section_gaps": dict(section_gaps),
        "assigned": total_assigned,
        "unavailable": len(unavailable),
    }
    return available + unavailable, summary


def load_data():
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    data["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for _, v in data["sections"].items():
        if "signal" in v:
            v["signal"] = max(0, min(100, v["signal"] + random.choice([-1, 0, 1])))
        if "engine_temp" in v:
            v["engine_temp"] = max(60, min(110, v["engine_temp"] + random.choice([-1, 0, 1])))
        if "fuel" in v:
            v["fuel"] = max(0, min(100, v["fuel"] + random.choice([0, 0, -1])))

    tactical = data.setdefault("tactical_map", {"range_nm": 6, "grid_label": "SECTOR GRID", "contacts": []})
    for c in tactical.get("contacts", []):
        c["bearing"] = int((c.get("bearing", 0) + random.choice([-2, -1, 0, 1, 2])) % 360)
        c["distance_nm"] = round(max(0.4, min(tactical.get("range_nm", 6), c.get("distance_nm", 1) + random.choice([-0.1, 0, 0.1]))), 1)

    alerts = [dict(a) for a in fetch_alerts()]
    data["alerts"] = alerts
    active_alerts = [a for a in alerts if a.get("status", "open") != "resolved"]
    data["summary"]["alerts"] = sum(1 for a in active_alerts if a.get("severity") != "info")
    data["summary"]["critical_alerts"] = sum(1 for a in active_alerts if a.get("severity") == "critical")
    data["summary"]["connected_sections"] = sum(1 for sec in data["sections"].values() if sec.get("status") != "OFFLINE")
    data["summary"]["uptime"] = "14h 22m"
    data["summary"]["mission_mode"] = "PATROL"

    state_key, watch_cfg = get_watch_state()
    crew = load_roster(data.get("crew", []))
    crew, watch_summary = auto_distribute_roster(crew, state_key)
    save_roster(crew)
    data["crew"] = crew
    data["watch"] = watch_summary
    data["watch"]["controller_roles"] = ["Commander", "Executive Officer"]
    data["watch"]["can_control"] = current_user() and current_user().get("role") in ["Commander", "Executive Officer"]
    data["summary"]["crew_total"] = len(crew)
    data["summary"]["crew_ready"] = sum(1 for m in crew if m.get("status") in ["On Watch", "On Duty", "Ready", "Available", "Tracking"])
    data["summary"]["surface_contacts"] = len([c for c in tactical.get("contacts", []) if c.get("type") != "Friendly Patrol"])
    data["summary"]["watch_state"] = watch_cfg["code"]
    data["summary"]["watch_readiness"] = watch_summary["readiness"]

    comm_signal = data["sections"].get("communications", {}).get("signal", 90)
    data["summary"]["threat_score"] = min(
        100,
        data["summary"]["critical_alerts"] * 30
        + data["summary"]["alerts"] * 8
        + (100 - comm_signal) // 2
        + len([c for c in tactical.get("contacts", []) if c.get("threat") == "critical"]) * 12,
    )
    data["summary"]["emergency_mode"] = session.get("emergency_mode", False)
    settings = get_settings_map()
    data["vessel"] = settings.get("vessel_label", data.get("vessel", "P252"))
    data["features"] = {
        "simulation": feature_enabled("feature_simulation"),
        "radar": feature_enabled("feature_radar"),
        "alert_sounds": feature_enabled("feature_alert_sounds"),
        "live_alerts": feature_enabled("feature_live_alerts"),
        "pdf": feature_enabled("feature_pdf"),
    }
    if not data["features"]["radar"]:
        data["tactical_map"]["contacts"] = []
    if data["summary"]["emergency_mode"]:
        data["summary"]["system_state"] = "EMERGENCY"
        data["summary"]["threat_level"] = "HIGH"
    elif data["summary"]["critical_alerts"] >= 2:
        data["summary"]["system_state"] = "ACTIVE"
        data["summary"]["threat_level"] = "HIGH"
    elif data["summary"]["critical_alerts"] == 1 or data["summary"]["alerts"] >= 3:
        data["summary"]["system_state"] = "ACTIVE"
        data["summary"]["threat_level"] = "MEDIUM"
    else:
        data["summary"]["system_state"] = "ACTIVE"
        data["summary"]["threat_level"] = "LOW"
    return apply_simulation(data)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        users = get_users_map(include_inactive=False)
        user = users.get(username)
        if user and user["password"] == password:
            session["username"] = username
            write_audit(username, "login", f"{user['role']} signed in")
            flash("Login successful.", "success")
            return redirect(url_for("index"))
        flash("Invalid username or password.", "error")
    return render_template("login.html", users=get_users_map())


@app.route("/logout")
def logout():
    user = session.get("username", "unknown")
    session.clear()
    write_audit(user, "logout", "User signed out")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    data = load_data()
    user = current_user()
    return render_template("index.html", data=data, accessible_sections=user["sections"], audit_rows=fetch_audit(10), latest_reports=fetch_reports(limit=8))


@app.route("/alerts")
@login_required
def alerts_center():
    data = load_data()
    severity = request.args.get("severity", "all")
    return render_template("alerts.html", data=data, severity=severity, alerts=fetch_alerts(severity=severity), audit_rows=fetch_audit(10))


@app.route("/alerts/new", methods=["POST"])
@login_required
def new_alert():
    if not can("create_alert"):
        flash("You do not have permission to create alerts.", "error")
        return redirect(url_for("alerts_center"))
    source = request.form.get("source", "General").strip() or "General"
    severity = request.form.get("severity", "warning").strip()
    message = request.form.get("message", "").strip()
    if source not in allowed_alert_sources():
        flash("You cannot create alerts for this source.", "error")
        return redirect(request.referrer or url_for("alerts_center"))
    if not message:
        flash("Alert message is required.", "error")
        return redirect(request.referrer or url_for("alerts_center"))
    db = get_db()
    db.execute(
        "INSERT INTO alerts(source,severity,message,created_by,created_at,status) VALUES(?,?,?,?,?,?)",
        (source, severity, message, current_user()["username"], datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "open"),
    )
    db.commit()
    write_audit(current_user()["username"], "create_alert", f"{severity} alert from {source}")
    flash("Alert created.", "success")
    return redirect(request.referrer or url_for("alerts_center"))


@app.route("/reports/new", methods=["POST"])
@login_required
def new_report():
    if not can("create_report"):
        flash("You do not have permission to create reports.", "error")
        return redirect(url_for("index"))
    section_name = request.form.get("section_name", "").strip()
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    status = request.form.get("status", "Open").strip()
    if section_name not in SECTION_META:
        flash("Invalid section.", "error")
        return redirect(url_for("index"))
    if not can_access(section_name):
        flash("You do not have access to this section.", "error")
        return redirect(url_for("index"))
    if not title or not content:
        flash("Title and content are required.", "error")
        return redirect(request.referrer or url_for("section", name=section_name))
    db = get_db()
    db.execute(
        "INSERT INTO reports(section_name,title,content,status,created_by,created_at) VALUES(?,?,?,?,?,?)",
        (section_name, title, content, status, current_user()["username"], datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )
    db.commit()
    write_audit(current_user()["username"], "create_report", f"Report added to {section_name}")
    flash("Report saved.", "success")
    return redirect(request.referrer or url_for("section", name=section_name))


@app.route("/section/<name>")
@login_required
def section(name):
    data = load_data()
    if name not in data["sections"]:
        return "Section not found", 404
    if not can_access(name):
        flash("Access denied for your current role.", "error")
        return redirect(url_for("index"))
    return render_template(
        "section.html",
        data=data,
        section_name=name,
        section_title=SECTION_META[name]["title"],
        section_icon=SECTION_META[name]["icon"],
        section_data=data["sections"][name],
        section_reports=fetch_reports(name, 12),
    )



@app.route("/crew")
@login_required
def crew_center():
    data = load_data()
    visible_sections = set(current_user()["sections"])
    crew_rows = [row for row in data.get("crew", []) if row.get("section") in visible_sections or can("view_all")]
    section_counts = {}
    shift_counts = defaultdict(int)
    for row in crew_rows:
        section_counts[row["section"]] = section_counts.get(row["section"], 0) + 1
        shift_counts[row.get("shift", "UNASSIGNED")] += 1
    state_key, watch_cfg = get_watch_state()
    return render_template(
        "crew.html",
        data=data,
        crew_rows=crew_rows,
        section_counts=section_counts,
        shift_counts=dict(shift_counts),
        state_key=state_key,
        watch_cfg=watch_cfg,
        watch_states=WATCH_STATE_CONFIG,
        section_requirements=SECTION_REQUIREMENTS,
    )




@app.route("/crew/add", methods=["POST"])
@login_required
def add_crew_member():
    if current_user().get("role") not in ["Commander", "Executive Officer", "Duty Officer"]:
        flash("Only Commander, XO, or Duty Officer can update the crew roster.", "error")
        return redirect(url_for("crew_center"))
    source_data = load_data()
    crew = load_roster(source_data.get("crew", []))
    primary_section = normalize_skill(request.form.get("primary_section", "bridge"))
    if primary_section not in SECTION_META:
        primary_section = "bridge"
    member = {
        "id": f"crew-{int(datetime.now().timestamp()*1000)}",
        "name": request.form.get("name", "").strip(),
        "service_number": request.form.get("service_number", "").strip(),
        "rank": request.form.get("rank", "Operator").strip() or "Operator",
        "role": request.form.get("role", "Operator").strip() or "Operator",
        "primary_section": primary_section,
        "secondary_sections": normalize_secondary_skills(request.form.get("secondary_sections", "")),
        "skill_level": request.form.get("skill_level", "Primary").strip() or "Primary",
        "availability": request.form.get("availability", "Available").strip() or "Available",
        "flexible": request.form.get("flexible") == "on",
        "can_lead": request.form.get("can_lead") == "on",
    }
    if not member["name"]:
        flash("Crew member name is required.", "error")
        return redirect(url_for("crew_center"))
    crew.append(member)
    state_key, _ = get_watch_state()
    distributed, _summary = auto_distribute_roster(crew, state_key)
    save_roster(distributed)
    write_audit(current_user()["username"], "crew_add", f"Added crew member {member['name']} ({member['role']})")
    flash(f"Crew member {member['name']} added and roster redistributed.", "success")
    return redirect(url_for("crew_center"))


@app.route("/watch-state/set", methods=["POST"])
@login_required
def set_watch_state_route():
    if current_user().get("role") not in ["Commander", "Executive Officer"]:
        flash("Only Commander or XO can change the watch state.", "error")
        return redirect(url_for("crew_center"))
    state = request.form.get("state", "2")
    if state not in WATCH_STATE_CONFIG:
        flash("Invalid watch state.", "error")
        return redirect(url_for("crew_center"))
    set_watch_state_value(state)
    crew = load_roster(load_data().get("crew", []))
    distributed, summary = auto_distribute_roster(crew, state)
    save_roster(distributed)
    write_audit(current_user()["username"], "watch_state", f"Watch state set to {WATCH_STATE_CONFIG[state]['label']}")
    flash(f"{WATCH_STATE_CONFIG[state]['label']} applied. Readiness {summary['readiness']}%.", "success")
    return redirect(url_for("crew_center"))


@app.route("/crew/auto-distribute", methods=["POST"])
@login_required
def auto_distribute_route():
    if current_user().get("role") not in ["Commander", "Executive Officer", "Duty Officer"]:
        flash("Only command watch roles can redistribute the crew.", "error")
        return redirect(url_for("crew_center"))
    state, _cfg = get_watch_state()
    crew = load_roster(load_data().get("crew", []))
    distributed, summary = auto_distribute_roster(crew, state)
    save_roster(distributed)
    write_audit(current_user()["username"], "auto_distribute", f"Auto distribution applied for state {state}")
    flash(f"Crew auto distribution completed. Readiness {summary['readiness']}%.", "success")
    return redirect(url_for("crew_center"))

@app.route("/permissions")
@login_required
def permissions_center():
    if not can("manage_roles") and not can("view_audit"):
        flash("You do not have permission to view the role matrix.", "error")
        return redirect(url_for("index"))
    return render_template(
        "permissions.html",
        users=get_users_map(),
        role_config=get_role_config_map(),
        all_sections=SECTION_META,
        all_actions=ALL_ACTIONS,
    )


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings_center():
    if not can("manage_roles"):
        flash("Only command-level accounts can edit system settings.", "error")
        return redirect(url_for("index"))
    if request.method == "POST":
        db = get_db()
        fields = [
            "system_name", "system_version", "brand_owner", "brand_mark", "organization",
            "vessel_label", "pdf_classification", "security_note", "login_notice", "command_motto", "map_sector_label",
            "accent_color", "accent_color_2", "danger_color", "theme_mode"
        ]
        toggles = ["feature_simulation", "feature_radar", "feature_alert_sounds", "feature_live_alerts", "feature_pdf"]
        for field in fields:
            value = request.form.get(field, DEFAULT_SETTINGS.get(field, "")).strip() or DEFAULT_SETTINGS.get(field, "")
            db.execute("REPLACE INTO settings(key, value) VALUES(?, ?)", (field, value))
        for field in toggles:
            value = "on" if request.form.get(field) == "on" else "off"
            db.execute("REPLACE INTO settings(key, value) VALUES(?, ?)", (field, value))
        db.commit()
        write_audit(session.get("username", "unknown"), "settings_update", "System settings updated from dashboard")
        flash("System settings updated.", "success")
        return redirect(url_for("settings_center"))
    return render_template("settings.html")


@app.route("/admin/roles/<role_name>/update", methods=["POST"])
@login_required
def update_role(role_name):
    if not can("manage_roles"):
        flash("You do not have permission to modify role permissions.", "error")
        return redirect(url_for("permissions_center"))
    db = get_db()
    exists = db.execute("SELECT 1 FROM roles WHERE name=?", (role_name,)).fetchone()
    if not exists:
        flash("Role not found.", "error")
        return redirect(url_for("permissions_center"))
    sections = [s for s in request.form.getlist("sections") if s in SECTION_META]
    actions = [a for a in request.form.getlist("actions") if a in ALL_ACTIONS]
    description = request.form.get("description", "").strip()
    if not sections:
        flash("Each role must have at least one section.", "error")
        return redirect(url_for("permissions_center"))
    db.execute("UPDATE roles SET description=? WHERE name=?", (description, role_name))
    db.execute("DELETE FROM role_sections WHERE role_name=?", (role_name,))
    db.execute("DELETE FROM role_actions WHERE role_name=?", (role_name,))
    for sec in sections:
        db.execute("INSERT INTO role_sections(role_name, section_name) VALUES(?,?)", (role_name, sec))
    for action in actions:
        db.execute("INSERT INTO role_actions(role_name, action_name) VALUES(?,?)", (role_name, action))
    db.commit()
    write_audit(current_user()["username"], "update_role", f"Updated role permissions for {role_name}")
    flash(f"Role '{role_name}' updated.", "success")
    return redirect(url_for("permissions_center"))


@app.route("/admin/users/create", methods=["POST"])
@login_required
def create_user():
    if not can("manage_roles"):
        flash("You do not have permission to manage users.", "error")
        return redirect(url_for("permissions_center"))
    username = request.form.get("username", "").strip().lower()
    display_name = request.form.get("display_name", "").strip()
    password = request.form.get("password", "").strip()
    role_name = request.form.get("role_name", "").strip()
    if not username or not display_name or not password or role_name not in get_role_config_map():
        flash("Fill all fields with a valid role.", "error")
        return redirect(url_for("permissions_center"))
    db = get_db()
    existing = db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone()
    if existing:
        flash("Username already exists.", "error")
        return redirect(url_for("permissions_center"))
    db.execute(
        "INSERT INTO users(username, password, role_name, display_name, is_active) VALUES(?,?,?,?,1)",
        (username, password, role_name, display_name),
    )
    db.commit()
    write_audit(current_user()["username"], "create_user", f"Created user {username} with role {role_name}")
    flash("User created.", "success")
    return redirect(url_for("permissions_center"))


@app.route("/admin/users/<username>/update", methods=["POST"])
@login_required
def update_user(username):
    if not can("manage_roles"):
        flash("You do not have permission to manage users.", "error")
        return redirect(url_for("permissions_center"))
    display_name = request.form.get("display_name", "").strip()
    role_name = request.form.get("role_name", "").strip()
    password = request.form.get("password", "").strip()
    is_active = 1 if request.form.get("is_active") == "on" else 0
    if role_name not in get_role_config_map() or not display_name:
        flash("Invalid user update.", "error")
        return redirect(url_for("permissions_center"))
    db = get_db()
    existing = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not existing:
        flash("User not found.", "error")
        return redirect(url_for("permissions_center"))
    if username == session.get("username") and not is_active:
        flash("You cannot deactivate your own active session.", "error")
        return redirect(url_for("permissions_center"))
    if password:
        db.execute("UPDATE users SET display_name=?, role_name=?, password=?, is_active=? WHERE username=?", (display_name, role_name, password, is_active, username))
    else:
        db.execute("UPDATE users SET display_name=?, role_name=?, is_active=? WHERE username=?", (display_name, role_name, is_active, username))
    db.commit()
    write_audit(current_user()["username"], "update_user", f"Updated user {username}")
    flash("User updated.", "success")
    return redirect(url_for("permissions_center"))


@app.route("/admin/users/<username>/delete", methods=["POST"])
@login_required
def delete_user(username):
    if not can("manage_roles"):
        flash("You do not have permission to delete users.", "error")
        return redirect(url_for("permissions_center"))
    if username == session.get("username"):
        flash("You cannot delete your own active account.", "error")
        return redirect(url_for("permissions_center"))
    db = get_db()
    existing = db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone()
    if not existing:
        flash("User not found.", "error")
        return redirect(url_for("permissions_center"))
    db.execute("DELETE FROM users WHERE username=?", (username,))
    db.commit()
    write_audit(current_user()["username"], "delete_user", f"Deleted user {username}")
    flash("User deleted.", "success")
    return redirect(url_for("permissions_center"))


@app.route("/alerts/<int:alert_id>/ack", methods=["POST"])
@login_required
def acknowledge_alert(alert_id):
    if not can("acknowledge_alert"):
        flash("You do not have permission to acknowledge alerts.", "error")
        return redirect(request.referrer or url_for("alerts_center"))
    db = get_db()
    alert = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if not alert:
        flash("Alert not found.", "error")
        return redirect(request.referrer or url_for("alerts_center"))
    db.execute(
        "UPDATE alerts SET status = ?, acknowledged_by = ?, acknowledged_at = ? WHERE id = ?",
        ("acknowledged", current_user()["username"], datetime.now().strftime("%Y-%m-%d %H:%M:%S"), alert_id),
    )
    db.commit()
    write_audit(current_user()["username"], "acknowledge_alert", f"Alert #{alert_id} acknowledged")
    flash("Alert acknowledged.", "success")
    return redirect(request.referrer or url_for("alerts_center"))


@app.route("/alerts/<int:alert_id>/resolve", methods=["POST"])
@login_required
def resolve_alert(alert_id):
    if not can("resolve_alert"):
        flash("You do not have permission to resolve alerts.", "error")
        return redirect(request.referrer or url_for("alerts_center"))
    db = get_db()
    alert = db.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if not alert:
        flash("Alert not found.", "error")
        return redirect(request.referrer or url_for("alerts_center"))
    db.execute(
        "UPDATE alerts SET status = ?, acknowledged_by = ?, acknowledged_at = ? WHERE id = ?",
        ("resolved", current_user()["username"], datetime.now().strftime("%Y-%m-%d %H:%M:%S"), alert_id),
    )
    db.commit()
    write_audit(current_user()["username"], "resolve_alert", f"Alert #{alert_id} resolved")
    flash("Alert resolved.", "success")
    return redirect(request.referrer or url_for("alerts_center"))


@app.route("/emergency/toggle", methods=["POST"])
@login_required
def toggle_emergency():
    if not can("toggle_emergency"):
        flash("Only Commander can control emergency mode.", "error")
        return redirect(request.referrer or url_for("index"))
    session["emergency_mode"] = not session.get("emergency_mode", False)
    state = "activated" if session["emergency_mode"] else "cleared"
    write_audit(current_user()["username"], "toggle_emergency", f"Emergency mode {state}")
    flash(f"Emergency mode {state}.", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/simulation")
@login_required
def simulation_center():
    data = load_data()
    return render_template("simulation.html", data=data, scenarios=SIMULATION_SCENARIOS, sim_state=get_simulation_state())


@app.route("/simulation/trigger", methods=["POST"])
@login_required
def simulation_trigger():
    scenario = request.form.get("scenario") or (request.json or {}).get("scenario")
    if scenario not in SIMULATION_SCENARIOS:
        return (jsonify({"ok": False, "error": "invalid scenario"}), 400) if request.is_json else redirect(url_for("simulation_center"))
    session["simulation_enabled"] = scenario != "standby"
    session["simulation_scenario"] = scenario
    write_audit(current_user()["username"], "simulation_trigger", f"Simulation set to {scenario}")
    if request.is_json:
        return jsonify({"ok": True, "simulation": get_simulation_state(), "status": load_data()})
    flash(f"Simulation scenario set to {SIMULATION_SCENARIOS[scenario]['label']}.", "success")
    return redirect(url_for("simulation_center"))


@app.route("/simulation/reset", methods=["POST"])
@login_required
def simulation_reset():
    session["simulation_enabled"] = False
    session["simulation_scenario"] = "standby"
    write_audit(current_user()["username"], "simulation_reset", "Simulation returned to standby")
    if request.is_json:
        return jsonify({"ok": True, "simulation": get_simulation_state(), "status": load_data()})
    flash("Simulation returned to standby.", "success")
    return redirect(url_for("simulation_center"))


@app.route("/api/status")
@login_required
def api_status():
    data = load_data()
    user = current_user()
    data["sections"] = {k: v for k, v in data["sections"].items() if k in user["sections"] or "view_all" in user["actions"]}
    data["user"] = user
    data["branding"] = get_branding()
    data["settings"] = get_settings_map()
    return jsonify(data)


def pdf_text(c, text, x, y, width=510, font="Helvetica", size=10, leading=3):
    c.setFont(font, size)
    lines = simpleSplit(text, font, size, width)
    for line in lines:
        c.drawString(x, y, line)
        y -= size + leading
    return y


def draw_cover(c, data, title, scope, branding):
    width, height = A4
    c.setFillColor(colors.HexColor("#06111a"))
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#0b1f2e"))
    c.rect(26, 26, width - 52, height - 52, fill=1, stroke=0)
    c.setStrokeColor(colors.HexColor("#34e8ff"))
    c.setLineWidth(1.5)
    c.rect(32, 32, width - 64, height - 64, fill=0, stroke=1)
    c.setStrokeColor(colors.HexColor("#7cffb2"))
    c.circle(width / 2, height - 165, 58, stroke=1, fill=0)
    c.circle(width / 2, height - 165, 36, stroke=1, fill=0)
    c.setFont("Helvetica-Bold", 34)
    c.setFillColor(colors.HexColor("#dffcff"))
    c.drawCentredString(width / 2, height - 260, branding["system_name"])
    c.setFont("Helvetica", 14)
    c.setFillColor(colors.HexColor("#89a2b7"))
    c.drawCentredString(width / 2, height - 286, branding["system_version"])
    c.setFont("Helvetica-Bold", 19)
    c.setFillColor(colors.HexColor("#34e8ff"))
    c.drawCentredString(width / 2, height - 338, title)
    c.setFont("Helvetica", 12)
    c.setFillColor(colors.white)
    c.drawCentredString(width / 2, height - 370, f"Vessel: {data['vessel']}    Scope: {scope.upper()}")
    c.drawCentredString(width / 2, height - 392, f"Threat Level: {data['summary']['threat_level']}    State: {data['summary']['system_state']}")
    c.setFillColor(colors.HexColor("#7cffb2"))
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(width / 2, 170, f"Prepared for: {branding['brand_owner']}")
    c.setFont("Helvetica", 11)
    c.setFillColor(colors.HexColor("#dffcff"))
    c.drawCentredString(width / 2, 145, branding["organization"])
    c.drawCentredString(width / 2, 126, datetime.now().strftime("%d %B %Y - %H:%M:%S"))
    c.setFillColor(colors.HexColor("#89a2b7"))
    c.drawCentredString(width / 2, 84, branding["pdf_classification"])
    c.setStrokeColor(colors.HexColor("#34e8ff"))
    c.line(92, 98, width - 92, 98)
    c.showPage()


def watermark(c, width, height, branding):
    c.saveState()
    c.setFont("Helvetica-Bold", 42)
    c.setFillGray(0.85, 0.14)
    c.translate(width / 2, height / 2)
    c.rotate(35)
    c.drawCentredString(0, 0, f"{BRANDING['brand_mark']} · {BRANDING['pdf_classification']}")
    c.restoreState()


def draw_page_header(c, data, title, branding):
    width, height = A4
    watermark(c, width, height, branding)
    c.setStrokeColor(colors.HexColor("#34e8ff"))
    c.setFillColor(colors.HexColor("#06111a"))
    c.rect(24, height - 86, width - 48, 54, stroke=1, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(38, height - 53, title)
    c.setFont("Helvetica", 10)
    c.setFillColor(colors.HexColor("#89a2b7"))
    c.drawString(38, height - 70, f"Prepared for: {branding['brand_owner']} | Vessel: {data['vessel']} | Threat: {data['summary']['threat_level']} | State: {data['summary']['system_state']}")
    c.drawRightString(width - 38, height - 53, data["timestamp"])
    c.drawRightString(width - 38, height - 70, branding["organization"])


def draw_page_footer(c, branding):
    width, _ = A4
    c.setFont("Helvetica", 9)
    c.setFillColor(colors.HexColor("#89a2b7"))
    c.drawString(28, 18, branding["pdf_classification"])
    c.drawRightString(width - 28, 18, f"{BRANDING['system_name']} · {BRANDING['system_version']}")


def build_pdf(data, scope="command"):
    branding = get_branding()
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    height = A4[1]
    title = "Official Command Report" if scope == "command" else f"Official Section Report - {SECTION_META[scope]['title']}"
    draw_cover(c, data, title, scope, branding)
    draw_page_header(c, data, title, branding)
    y = height - 110

    def new_page(page_title):
        nonlocal y
        draw_page_footer(c, branding)
        c.showPage()
        draw_page_header(c, data, page_title, branding)
        y = height - 110

    y = pdf_text(c, "Executive Summary", 40, y, font="Helvetica-Bold", size=13)
    summary_line = f"System State: {data['summary']['system_state']} | Threat Level: {data['summary']['threat_level']} | Open Alerts: {data['summary']['alerts']} | Critical Alerts: {data['summary']['critical_alerts']} | Connected Sections: {data['summary']['connected_sections']}/6 | Mission Mode: {data['summary']['mission_mode']}"
    y = pdf_text(c, summary_line, 48, y, width=500)
    y -= 8
    y = pdf_text(c, "Global Alerts", 40, y, font="Helvetica-Bold", size=12)
    for alert in data["alerts"]:
        if y < 95:
            new_page(title)
        y = pdf_text(c, f"- [{alert['severity'].upper()}] {alert['source']}: {alert['message']} ({alert['created_at']})", 50, y)
    y -= 8
    scopes = list(data["sections"].keys()) if scope == "command" else [scope]
    for sec_name in scopes:
        sec = data["sections"][sec_name]
        reports = fetch_reports(sec_name, 8)
        if y < 150:
            new_page(title)
        y = pdf_text(c, f"Section: {SECTION_META[sec_name]['title']} | Status: {sec.get('status', 'N/A')}", 40, y, font="Helvetica-Bold", size=12)
        for k, v in sec.items():
            if isinstance(v, list):
                if y < 120:
                    new_page(title)
                y = pdf_text(c, f"{k.replace('_', ' ').title()}:", 50, y, font="Helvetica-Bold", size=10)
                for item in v[:5]:
                    if y < 95:
                        new_page(title)
                    y = pdf_text(c, "  - " + ", ".join(f"{a}: {b}" for a, b in item.items()), 60, y)
            else:
                if y < 95:
                    new_page(title)
                y = pdf_text(c, f"{k.replace('_', ' ').title()}: {v}", 50, y)
        if y < 120:
            new_page(title)
        y = pdf_text(c, "Recent Reports:", 50, y, font="Helvetica-Bold", size=10)
        for r in reports:
            if y < 110:
                new_page(title)
            y = pdf_text(c, f"  - {r['created_at']} | {r['title']} | {r['status']} | {r['created_by']}", 60, y)
            y = pdf_text(c, f"    {r['content']}", 70, y, width=470)
        y -= 8

    draw_page_footer(c, branding)
    c.save()
    buffer.seek(0)
    return buffer


@app.route("/report/pdf")
@login_required
def report_pdf():
    if not can("export_pdf"):
        flash("You do not have permission to export PDF.", "error")
        return redirect(url_for("index"))
    scope = request.args.get("scope", "command")
    if scope != "command" and not can_access(scope):
        flash("Access denied for requested report scope.", "error")
        return redirect(url_for("index"))
    data = load_data()
    pdf = build_pdf(data, scope)
    filename_scope = scope if scope == "command" else SECTION_META[scope]["title"].replace(" ", "_")
    return send_file(pdf, as_attachment=True, download_name=f"CNCS_{filename_scope}_Official_Report.pdf", mimetype="application/pdf")



init_db()


def find_available_port(preferred=5000):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def log_runtime_error(exc):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {type(exc).__name__}: {exc}\n")
            f.write(traceback.format_exc())
            f.write("\n")
    except Exception:
        pass


def open_browser_later(url, delay=1.2):
    try:
        threading.Timer(delay, lambda: webbrowser.open(url)).start()
    except Exception:
        pass


if __name__ == "__main__":
    try:
        port = find_available_port(5000)
        open_browser_later(f"http://127.0.0.1:{port}")
        app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
    except Exception as exc:
        log_runtime_error(exc)
        raise
