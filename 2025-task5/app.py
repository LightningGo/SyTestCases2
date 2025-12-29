"""
Дневник путешествий на Flask
"""
from flask import Flask, render_template, request, redirect, session, flash
import sqlite3
from datetime import datetime
from functools import wraps

app = Flask(__name__)
app.secret_key = 'travel123'

def init_db():
    conn = sqlite3.connect('travel.db')
    conn.execute('PRAGMA encoding = "UTF-8"')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS trips (
        id INTEGER PRIMARY KEY,
        user_id INTEGER,
        title TEXT,
        description TEXT,
        location TEXT,
        latitude REAL,
        longitude REAL,
        image_url TEXT,
        cost REAL,
        places_to_visit TEXT,
        transport_rating INTEGER,
        safety_rating INTEGER,
        population_rating INTEGER,
        nature_rating INTEGER,
        created_at TEXT
    )''')
    
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect('travel.db')
    conn.execute('PRAGMA encoding = "UTF-8"')
    conn.row_factory = sqlite3.Row
    return conn

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect('/login')
        return f(*args, **kwargs)
    return decorated

@app.route('/')
def index():
    db = get_db()
    trips = db.execute('''
        SELECT t.*, u.username FROM trips t
        JOIN users u ON t.user_id = u.id
        ORDER BY t.created_at DESC
    ''').fetchall()
    db.close()
    return render_template('index.html', trips=trips)

@app.route('/trip/<int:id>')
def trip_detail(id):
    db = get_db()
    trip = db.execute('''
        SELECT t.*, u.username FROM trips t
        JOIN users u ON t.user_id = u.id
        WHERE t.id = ?
    ''', (id,)).fetchone()
    db.close()
    
    if not trip:
        return 'Не найдено', 404
    return render_template('trip.html', trip=trip)

@app.route('/trip/new', methods=['GET', 'POST'])
@login_required
def new_trip():
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        location = request.form['location']
        latitude = request.form.get('latitude', '')
        longitude = request.form.get('longitude', '')
        image_url = request.form.get('image_url', '')
        cost = request.form.get('cost', 0)
        places = request.form.get('places_to_visit', '')
        
        transport = request.form.get('transport_rating', 0)
        safety = request.form.get('safety_rating', 0)
        population = request.form.get('population_rating', 0)
        nature = request.form.get('nature_rating', 0)
        
        lat = float(latitude) if latitude else None
        lng = float(longitude) if longitude else None
        cost_val = float(cost) if cost else 0
        
        db = get_db()
        db.execute('''INSERT INTO trips 
                     (user_id, title, description, location, latitude, longitude, 
                      image_url, cost, places_to_visit, transport_rating, safety_rating,
                      population_rating, nature_rating, created_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (session['user_id'], title, description, location, lat, lng,
                   image_url, cost_val, places, 
                   int(transport) if transport else None,
                   int(safety) if safety else None,
                   int(population) if population else None,
                   int(nature) if nature else None,
                   datetime.now().strftime('%Y-%m-%d %H:%M')))
        db.commit()
        db.close()
        flash('Добавлено!')
        return redirect('/')
    return render_template('trip_form.html')

@app.route('/trip/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_trip(id):
    db = get_db()
    trip = db.execute('SELECT * FROM trips WHERE id=? AND user_id=?', 
                     (id, session['user_id'])).fetchone()
    
    if not trip:
        return 'Нет доступа', 403
    
    if request.method == 'POST':
        lat = request.form.get('latitude', '')
        lng = request.form.get('longitude', '')
        cost = request.form.get('cost', 0)
        
        transport = request.form.get('transport_rating', 0)
        safety = request.form.get('safety_rating', 0)
        population = request.form.get('population_rating', 0)
        nature = request.form.get('nature_rating', 0)
        
        db.execute('''UPDATE trips SET title=?, description=?, location=?, 
                     latitude=?, longitude=?, image_url=?, cost=?, places_to_visit=?,
                     transport_rating=?, safety_rating=?, population_rating=?, nature_rating=?
                     WHERE id=?''',
                  (request.form['title'], request.form['description'],
                   request.form['location'],
                   float(lat) if lat else None, float(lng) if lng else None,
                   request.form.get('image_url', ''),
                   float(cost) if cost else 0,
                   request.form.get('places_to_visit', ''),
                   int(transport) if transport else None,
                   int(safety) if safety else None,
                   int(population) if population else None,
                   int(nature) if nature else None,
                   id))
        db.commit()
        db.close()
        flash('Обновлено!')
        return redirect(f'/trip/{id}')
    
    db.close()
    return render_template('trip_form.html', trip=trip)

@app.route('/trip/<int:id>/delete')
@login_required
def delete_trip(id):
    db = get_db()
    db.execute('DELETE FROM trips WHERE id=? AND user_id=?', (id, session['user_id']))
    db.commit()
    db.close()
    flash('Удалено!')
    return redirect('/')

@app.route('/my_trips')
@login_required
def my_trips():
    db = get_db()
    trips = db.execute('SELECT * FROM trips WHERE user_id = ? ORDER BY created_at DESC', 
                      (session['user_id'],)).fetchall()
    db.close()
    return render_template('my_trips.html', trips=trips)

@app.route('/user/<int:id>')
def user_profile(id):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE id=?', (id,)).fetchone()
    trips = db.execute('SELECT * FROM trips WHERE user_id=? ORDER BY created_at DESC', 
                      (id,)).fetchall()
    db.close()
    return render_template('profile.html', user=user, trips=trips)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        db = get_db()
        try:
            db.execute('INSERT INTO users (username, password) VALUES (?, ?)',
                      (request.form['username'], request.form['password']))
            db.commit()
            flash('Регистрация успешна!')
            return redirect('/login')
        except:
            flash('Пользователь существует')
        db.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE username=? AND password=?',
                         (request.form['username'], request.form['password'])).fetchone()
        db.close()
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect('/')
        flash('Неверные данные')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5002)
