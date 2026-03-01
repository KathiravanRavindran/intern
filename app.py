import sqlite3
from flask import Flask, render_template, request, redirect, session, url_for, flash

app = Flask(__name__)
app.secret_key = "skillmatch_secret_key"

# --- DATABASE SETUP ---
def get_db():
    conn = sqlite3.connect('portal.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with app.app_context():
        db = get_db()
        # Users Table
        db.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            skills TEXT DEFAULT ''
        )''')
        # Internships Table
        db.execute('''CREATE TABLE IF NOT EXISTS internships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recruiter_id INTEGER,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            required_skills TEXT NOT NULL,
            FOREIGN KEY(recruiter_id) REFERENCES users(id)
        )''')
        # Applications Table
        db.execute('''CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            internship_id INTEGER,
            score INTEGER,
            FOREIGN KEY(student_id) REFERENCES users(id),
            FOREIGN KEY(internship_id) REFERENCES internships(id)
        )''')
        db.commit()

init_db()

# --- MATCHING ALGORITHM ---
def calculate_score(student_skills, job_skills):
    s_set = set(s.lower().strip() for s in student_skills.split(',') if s.strip())
    j_set = set(j.lower().strip() for j in job_skills.split(',') if j.strip())
    if not j_set: return 0
    matches = s_set.intersection(j_set)
    return int((len(matches) / len(j_set)) * 100)

# --- ROUTES ---
@app.route('/')
def index():
    return render_template('login.html')

@app.route('/auth', methods=['POST'])
def auth():
    email = request.form.get('email')
    password = request.form.get('password')
    action = request.form.get('action')
    
    db = get_db()
    if action == "register":
        role = request.form.get('role')
        name = request.form.get('name')
        skills = request.form.get('skills', '')
        try:
            db.execute("INSERT INTO users (email, password, name, role, skills) VALUES (?, ?, ?, ?, ?)",
                       (email, password, name, role, skills))
            db.commit()
            flash("Registration successful! Please login.")
        except:
            flash("Email already exists.")
        return redirect(url_for('index'))
    
    user = db.execute("SELECT * FROM users WHERE email = ? AND password = ?", (email, password)).fetchone()
    if user:
        session.update({"id": user['id'], "role": user['role'], "name": user['name']})
        return redirect(url_for('dashboard'))
    flash("Invalid login.")
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'id' not in session: return redirect(url_for('index'))
    db = get_db()
    
    if session['role'] == 'student':
        user = db.execute("SELECT skills FROM users WHERE id = ?", (session['id'],)).fetchone()
        jobs_rows = db.execute("SELECT * FROM internships").fetchall()
        jobs = []
        for row in jobs_rows:
            job = dict(row)
            job['score'] = calculate_score(user['skills'], job['required_skills'])
            jobs.append(job)
        return render_template('student_dash.html', jobs=sorted(jobs, key=lambda x: x['score'], reverse=True))
    
    else: # Recruiter
        jobs = db.execute("SELECT * FROM internships WHERE recruiter_id = ?", (session['id'],)).fetchall()
        candidates = db.execute("""
            SELECT a.score, u.name as s_name, u.skills, i.title 
            FROM applications a 
            JOIN users u ON a.student_id = u.id 
            JOIN internships i ON a.internship_id = i.id 
            WHERE i.recruiter_id = ?""", (session['id'],)).fetchall()
        return render_template('recruiter_dash.html', jobs=jobs, candidates=candidates)

@app.route('/post_job', methods=['POST'])
def post_job():
    db = get_db()
    db.execute("INSERT INTO internships (recruiter_id, title, company, required_skills) VALUES (?, ?, ?, ?)",
               (session['id'], request.form.get('title'), request.form.get('company'), request.form.get('skills')))
    db.commit()
    return redirect(url_for('dashboard'))

@app.route('/apply/<int:job_id>/<int:score>')
def apply(job_id, score):
    db = get_db()
    db.execute("INSERT INTO applications (student_id, internship_id, score) VALUES (?, ?, ?)",
               (session['id'], job_id, score))
    db.commit()
    flash("Applied successfully!")
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)