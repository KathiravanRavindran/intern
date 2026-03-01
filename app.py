from flask import Flask, render_template, request, redirect, session, url_for
from supabase import create_client, Client

app = Flask(__name__)
app.secret_key = "senior_dev_secret_key"

# --- SUPABASE CONFIG ---
URL = "https://nffyfkraqmugtldxyhwx.supabase.co"
KEY = "sb_secret_XDAI0kR8CkvkxgHclcIFyg_e76KYWFU"
supabase: Client = create_client(URL, KEY)

# --- SKILL MATCHING LOGIC ---
def calculate_score(student_skills, job_skills):
    if not job_skills: return 0
    s_set = set(s.lower().strip() for s in student_skills)
    j_set = set(j.lower().strip() for j in job_skills)
    matches = s_set.intersection(j_set)
    return int((len(matches) / len(j_set)) * 100)

# --- ROUTES ---
@app.route('/')
def index():
    return render_template('login.html')

@app.route('/auth', methods=['POST'])
def auth():
    email, password, action = request.form.get('email'), request.form.get('password'), request.form.get('action')
    
    if action == "register":
        role = request.form.get('role')
        name = request.form.get('name')
        skills = [s.strip() for s in request.form.get('skills', '').split(',')] if role == 'student' else []
        supabase.table("users").insert({"email": email, "password": password, "name": name, "role": role, "skills": skills}).execute()
        return redirect('/')
    
    # Login Logic
    user = supabase.table("users").select("*").eq("email", email).eq("password", password).execute()
    if user.data:
        session.update({"id": user.data[0]['id'], "role": user.data[0]['role'], "name": user.data[0]['name']})
        return redirect(url_for('dashboard'))
    return "Login Failed"

@app.route('/dashboard')
def dashboard():
    if 'id' not in session: return redirect('/')
    
    if session['role'] == 'student':
        student = supabase.table("users").select("skills").eq("id", session['id']).single().execute()
        jobs = supabase.table("internships").select("*").execute()
        results = []
        for j in jobs.data:
            j['score'] = calculate_score(student.data['skills'], j['required_skills'])
            results.append(j)
        return render_template('student_dash.html', jobs=sorted(results, key=lambda x: x['score'], reverse=True))
    
    else: # Recruiter View
        jobs = supabase.table("internships").select("*").eq("recruiter_id", session['id']).execute()
        # Fetch students who "applied" or matched high
        candidates = supabase.table("applications").select("*, users(name, skills), internships(title)").execute()
        return render_template('recruiter_dash.html', jobs=jobs.data, candidates=candidates.data)

@app.route('/apply/<job_id>/<int:score>')
def apply(job_id, score):
    supabase.table("applications").insert({"student_id": session['id'], "internship_id": job_id, "score": score}).execute()
    return redirect(url_for('dashboard'))

@app.route('/post_job', methods=['POST'])
def post_job():
    skills = [s.strip() for s in request.form.get('skills').split(',')]
    supabase.table("internships").insert({
        "recruiter_id": session['id'], "title": request.form.get('title'),
        "company": request.form.get('company'), "required_skills": skills
    }).execute()
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

if __name__ == '__main__':
    app.run(debug=True)