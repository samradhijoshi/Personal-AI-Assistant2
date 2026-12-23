import sqlite3
from datetime import date, timedelta

import pandas as pd
import streamlit as st

DB_PATH = "assistant.db"


def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db():
    with get_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS study_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL, subject TEXT NOT NULL,
            hours REAL NOT NULL, notes TEXT)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            skill TEXT NOT NULL, progress INTEGER NOT NULL, target TEXT)""")


def get_study_logs():
    df = pd.read_sql_query("SELECT * FROM study_logs ORDER BY date DESC, id DESC", get_connection())
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


def get_skills():
    return pd.read_sql_query("SELECT * FROM skills ORDER BY id DESC", get_connection())


def add_study_log(study_date, subject, hours, notes):
    with get_connection() as conn:
        conn.execute("INSERT INTO study_logs (date, subject, hours, notes) VALUES (?, ?, ?, ?)",
                     (study_date.isoformat(), subject.strip(), hours, notes.strip()))


def add_skill(skill, progress, target):
    with get_connection() as conn:
        conn.execute("INSERT INTO skills (skill, progress, target) VALUES (?, ?, ?)",
                     (skill.strip(), progress, target.strip()))


def update_skill_progress(skill_id, progress):
    with get_connection() as conn:
        conn.execute("UPDATE skills SET progress = ? WHERE id = ?", (progress, skill_id))


def calculate_streak(logs):
    if logs.empty:
        return 0
    study_dates = set(logs["date"])
    current = date.today()
    if current not in study_dates:
        current -= timedelta(days=1)
    streak = 0
    while current in study_dates:
        streak += 1
        current -= timedelta(days=1)
    return streak


def get_summary():
    logs = get_study_logs()
    skills = get_skills()
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    if logs.empty:
        today_hours = week_hours = total_hours = streak = 0
    else:
        today_hours = logs.loc[logs["date"] == today, "hours"].sum()
        week_hours = logs.loc[logs["date"] >= week_start, "hours"].sum()
        total_hours = logs["hours"].sum()
        streak = calculate_streak(logs)
    avg_skill = round(skills["progress"].mean(), 1) if not skills.empty else 0
    return {"today_hours": today_hours, "week_hours": week_hours, "total_hours": total_hours,
            "streak": streak, "avg_skill": avg_skill, "logs": logs, "skills": skills}


def dashboard_page():
    st.title("Growth Dashboard")
    st.caption("Track your study consistency and career progress.")
    summary = get_summary()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Hours Today", f"{summary['today_hours']:.1f}")
    c2.metric("This Week", f"{summary['week_hours']:.1f}")
    c3.metric("Study Streak", f"{summary['streak']} days")
    c4.metric("Avg. Skill", f"{summary['avg_skill']:.0f}%")
    st.divider()

    st.subheader("Study Hours - Last 14 Days")
    logs = summary["logs"]
    all_dates = pd.date_range(end=pd.Timestamp.today().normalize(), periods=14)
    if logs.empty:
        daily = pd.Series(0.0, index=all_dates)
    else:
        temp = logs.copy()
        temp["date"] = pd.to_datetime(temp["date"])
        daily = temp.groupby("date")["hours"].sum().reindex(all_dates, fill_value=0)
    st.line_chart(pd.DataFrame({"Hours": daily.values}, index=daily.index.strftime("%b %d")))

    st.subheader("Career Skill Progress")
    skills = summary["skills"]
    if skills.empty:
        st.info("Add a skill from the Career Growth page to see your progress chart.")
    else:
        st.bar_chart(skills.set_index("skill")["progress"])
        for _, row in skills.iterrows():
            st.write(f"**{row['skill']}** - {row['progress']}%")
            st.progress(int(row["progress"]))


def study_page():
    st.title("Smart Study Tracker")
    st.caption("Log study sessions and build consistency.")
    with st.form("study_form", clear_on_submit=True):
        subject = st.text_input("Subject or topic", placeholder="e.g. Python, DSA, English")
        hours = st.number_input("Hours studied", min_value=0.25, max_value=24.0, value=1.0, step=0.25)
        study_date = st.date_input("Date", value=date.today())
        notes = st.text_area("Notes", placeholder="What did you learn?")
        if st.form_submit_button("Add Study Session"):
            if not subject.strip():
                st.error("Please enter a subject.")
            else:
                add_study_log(study_date, subject, hours, notes)
                st.success("Study session saved.")
                st.rerun()
    st.divider()
    st.subheader("Recent Study Sessions")
    logs = get_study_logs()
    if logs.empty:
        st.info("No study sessions yet. Add your first one above.")
    else:
        shown = logs.copy()
        shown.columns = ["ID", "Date", "Subject", "Hours", "Notes"]
        st.dataframe(shown, use_container_width=True, hide_index=True)


def career_page():
    st.title("Career Growth")
    st.caption("Track the skills you need for your next career step.")
    with st.form("skill_form", clear_on_submit=True):
        skill = st.text_input("Skill", placeholder="e.g. Python, Communication, SQL")
        progress = st.slider("Current progress", 0, 100, 10)
        target = st.text_input("Target", placeholder="e.g. Job-ready by June")
        if st.form_submit_button("Add Skill"):
            if not skill.strip():
                st.error("Please enter a skill.")
            else:
                add_skill(skill, progress, target)
                st.success("Skill added.")
                st.rerun()
    st.divider()
    st.subheader("Update Progress")
    skills = get_skills()
    if skills.empty:
        st.info("Add a skill first.")
        return
    options = {f"{r['skill']} ({r['progress']}%)": r["id"] for _, r in skills.iterrows()}
    selected = st.selectbox("Choose a skill", list(options.keys()))
    skill_id = options[selected]
    current = int(skills.loc[skills["id"] == skill_id, "progress"].iloc[0])
    new_progress = st.slider("New progress", 0, 100, current, key=f"progress_{skill_id}")
    if st.button("Save Progress"):
        update_skill_progress(int(skill_id), new_progress)
        st.success("Progress updated.")
        st.rerun()
    st.divider()
    st.subheader("Your Skills")
    for _, row in skills.iterrows():
        st.write(f"**{row['skill']}** - {row['progress']}%")
        if row["target"]:
            st.caption(f"Goal: {row['target']}")
        st.progress(int(row["progress"]))


def assistant_reply(question):
    q = question.lower()
    summary = get_summary()
    logs, skills = summary["logs"], summary["skills"]

    if "study" in q or "progress" in q:
        if logs.empty:
            return ("You have not logged any study sessions yet. Start with one focused "
                    "25-minute session today. Small consistent sessions beat long irregular ones.")
        advice = (f"You studied {summary['week_hours']:.1f} hours this week and your current "
                  f"streak is {summary['streak']} days. ")
        if summary["week_hours"] < 5:
            advice += "Try adding two 45-minute sessions this week to build momentum."
        else:
            advice += "Your consistency is good. Focus on active recall and practice questions."
        return advice

    if "career" in q or "skill" in q:
        if skills.empty:
            return ("Add at least one career skill first. Pick the skill most requested in "
                    "jobs you want, then update its progress weekly.")
        weakest = skills.loc[skills["progress"].idxmin()]
        strongest = skills.loc[skills["progress"].idxmax()]
        return (f"Your average skill progress is {summary['avg_skill']:.0f}%. "
                f"Your strongest area is {strongest['skill']} at {strongest['progress']}%, "
                f"while {weakest['skill']} needs the most attention at {weakest['progress']}%. "
                "Spend two focused sessions this week on the weaker skill.")

    if "plan" in q or "routine" in q:
        return ("Here is a simple weekly plan:\n\n"
                "1. Choose one main study topic and one career skill.\n"
                "2. Study for 45 minutes on four days.\n"
                "3. Spend 30 minutes on your career skill twice a week.\n"
                "4. Review your dashboard every Sunday and update your progress.")

    if "motivat" in q or "stuck" in q:
        return ("Progress rarely feels dramatic day to day. Log one small session today, "
                "even if it is only 20 minutes. The dashboard will show the compounding effect.")

    return ("I can help with study planning, career skills, progress review, and weekly routines. "
            "Try asking: 'How is my study progress?' or 'What career skill should I improve?'")


def assistant_page():
    st.title("AI Coach")
    st.caption("A simple built-in coach that uses your study and career data.")
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content":
            "Hi! I can review your study consistency and career progress. Ask me what to focus on this week."}]
    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.write(m["content"])
    prompt = st.chat_input("Ask about your study or career progress...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.session_state.messages.append({"role": "assistant", "content": assistant_reply(prompt)})
        st.rerun()


st.set_page_config(page_title="Personal AI Assistant", page_icon="📈", layout="wide")
init_db()

st.sidebar.title("Personal AI Assistant")
st.sidebar.caption("Study smarter. Grow your career.")
page = st.sidebar.radio("Navigate", ["Dashboard", "Study Tracker", "Career Growth", "AI Coach"])
st.sidebar.divider()
st.sidebar.caption("Data is stored in assistant.db")

if page == "Dashboard":
    dashboard_page()
elif page == "Study Tracker":
    study_page()
elif page == "Career Growth":
    career_page()
else:
    assistant_page()
