"""
Простое приложение блога на Flask
"""
from flask import Flask, render_template, request, redirect, session, flash
import sqlite3
from datetime import datetime
from functools import wraps

app = Flask(__name__)
app.secret_key = 'secret123'

def init_db():
    conn = sqlite3.connect('blog.db')
    conn.execute('PRAGMA encoding = "UTF-8"')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY, 
        username TEXT UNIQUE, 
        password TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY,
        user_id INTEGER,
        title TEXT,
        content TEXT,
        tags TEXT,
        is_private INTEGER DEFAULT 0,
        created_at TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS follows (
        follower_id INTEGER,
        following_id INTEGER,
        PRIMARY KEY (follower_id, following_id)
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY,
        post_id INTEGER,
        user_id INTEGER,
        content TEXT,
        created_at TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS access_requests (
        post_id INTEGER,
        user_id INTEGER,
        approved INTEGER DEFAULT 0,
        PRIMARY KEY (post_id, user_id)
    )''')
    
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect('blog.db')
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
    tag = request.args.get('tag', '')
    
    if tag:
        posts = db.execute('''
            SELECT p.*, u.username FROM posts p 
            JOIN users u ON p.user_id = u.id 
            WHERE p.tags LIKE ?
            ORDER BY p.created_at DESC
        ''', (f'%{tag}%',)).fetchall()
    else:
        posts = db.execute('''
            SELECT p.*, u.username FROM posts p 
            JOIN users u ON p.user_id = u.id 
            ORDER BY p.created_at DESC
        ''').fetchall()
    
    db.close()
    return render_template('index.html', posts=posts, current_tag=tag)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        try:
            db.execute('INSERT INTO users (username, password) VALUES (?, ?)', 
                      (username, password))
            db.commit()
            flash('Регистрация успешна!')
            return redirect('/login')
        except:
            flash('Пользователь уже существует')
        db.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE username=? AND password=?', 
                         (username, password)).fetchone()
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

@app.route('/post/new', methods=['GET', 'POST'])
@login_required
def new_post():
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        tags = request.form.get('tags', '')
        is_private = 1 if request.form.get('is_private') else 0
        
        db = get_db()
        db.execute('''INSERT INTO posts (user_id, title, content, tags, is_private, created_at) 
                     VALUES (?, ?, ?, ?, ?, ?)''',
                  (session['user_id'], title, content, tags, is_private, 
                   datetime.now().strftime('%Y-%m-%d %H:%M')))
        db.commit()
        db.close()
        return redirect('/')
    return render_template('post_form.html')

@app.route('/post/<int:id>')
def view_post(id):
    db = get_db()
    post = db.execute('''SELECT p.*, u.username FROM posts p 
                        JOIN users u ON p.user_id = u.id WHERE p.id = ?''', (id,)).fetchone()
    
    if not post:
        return 'Пост не найден', 404
    
    can_view = True
    if post['is_private']:
        if 'user_id' not in session:
            can_view = False
        elif session['user_id'] != post['user_id']:
            access = db.execute('''SELECT * FROM access_requests 
                                  WHERE post_id=? AND user_id=? AND approved=1''',
                               (id, session['user_id'])).fetchone()
            can_view = access is not None
    
    comments = db.execute('''SELECT c.*, u.username FROM comments c 
                            JOIN users u ON c.user_id = u.id 
                            WHERE c.post_id = ? ORDER BY c.created_at''', (id,)).fetchall()
    db.close()
    
    return render_template('post.html', post=post, comments=comments, can_view=can_view)

@app.route('/post/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_post(id):
    db = get_db()
    post = db.execute('SELECT * FROM posts WHERE id=? AND user_id=?', 
                     (id, session['user_id'])).fetchone()
    if not post:
        return 'Нет доступа', 403
    
    if request.method == 'POST':
        db.execute('''UPDATE posts SET title=?, content=?, tags=?, is_private=? WHERE id=?''',
                  (request.form['title'], request.form['content'], 
                   request.form.get('tags', ''), 1 if request.form.get('is_private') else 0, id))
        db.commit()
        db.close()
        return redirect(f'/post/{id}')
    
    db.close()
    return render_template('post_form.html', post=post)

@app.route('/post/<int:id>/delete')
@login_required
def delete_post(id):
    db = get_db()
    db.execute('DELETE FROM posts WHERE id=? AND user_id=?', (id, session['user_id']))
    db.execute('DELETE FROM comments WHERE post_id=?', (id,))
    db.commit()
    db.close()
    return redirect('/')

@app.route('/post/<int:id>/comment', methods=['POST'])
@login_required
def add_comment(id):
    content = request.form['content']
    db = get_db()
    db.execute('''INSERT INTO comments (post_id, user_id, content, created_at) 
                 VALUES (?, ?, ?, ?)''',
              (id, session['user_id'], content, datetime.now().strftime('%Y-%m-%d %H:%M')))
    db.commit()
    db.close()
    return redirect(f'/post/{id}')

@app.route('/post/<int:id>/request_access')
@login_required
def request_access(id):
    db = get_db()
    try:
        db.execute('INSERT INTO access_requests (post_id, user_id) VALUES (?, ?)',
                  (id, session['user_id']))
        db.commit()
        flash('Запрос отправлен')
    except:
        flash('Запрос уже отправлен')
    db.close()
    return redirect(f'/post/{id}')

@app.route('/my_posts/requests')
@login_required
def access_requests():
    db = get_db()
    requests = db.execute('''
        SELECT ar.*, p.title, u.username FROM access_requests ar
        JOIN posts p ON ar.post_id = p.id
        JOIN users u ON ar.user_id = u.id
        WHERE p.user_id = ? AND ar.approved = 0
    ''', (session['user_id'],)).fetchall()
    db.close()
    return render_template('requests.html', requests=requests)

@app.route('/approve_access/<int:post_id>/<int:user_id>')
@login_required
def approve_access(post_id, user_id):
    db = get_db()
    db.execute('UPDATE access_requests SET approved=1 WHERE post_id=? AND user_id=?',
              (post_id, user_id))
    db.commit()
    db.close()
    return redirect('/my_posts/requests')

@app.route('/user/<int:id>')
def user_profile(id):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE id=?', (id,)).fetchone()
    posts = db.execute('''SELECT * FROM posts WHERE user_id=? AND is_private=0 
                         ORDER BY created_at DESC''', (id,)).fetchall()
    
    is_following = False
    if 'user_id' in session:
        follow = db.execute('SELECT * FROM follows WHERE follower_id=? AND following_id=?',
                           (session['user_id'], id)).fetchone()
        is_following = follow is not None
    
    db.close()
    return render_template('profile.html', user=user, posts=posts, is_following=is_following)

@app.route('/follow/<int:id>')
@login_required
def follow(id):
    if id == session['user_id']:
        return redirect(f'/user/{id}')
    db = get_db()
    try:
        db.execute('INSERT INTO follows (follower_id, following_id) VALUES (?, ?)',
                  (session['user_id'], id))
        db.commit()
    except:
        pass
    db.close()
    return redirect(f'/user/{id}')

@app.route('/unfollow/<int:id>')
@login_required
def unfollow(id):
    db = get_db()
    db.execute('DELETE FROM follows WHERE follower_id=? AND following_id=?',
              (session['user_id'], id))
    db.commit()
    db.close()
    return redirect(f'/user/{id}')

@app.route('/feed')
@login_required
def feed():
    db = get_db()
    posts = db.execute('''
        SELECT p.*, u.username FROM posts p
        JOIN users u ON p.user_id = u.id
        JOIN follows f ON f.following_id = p.user_id
        WHERE f.follower_id = ?
        ORDER BY p.created_at DESC
    ''', (session['user_id'],)).fetchall()
    db.close()
    return render_template('feed.html', posts=posts)

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
