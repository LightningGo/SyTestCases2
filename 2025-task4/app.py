"""
Книжный магазин на Flask
"""
from flask import Flask, render_template, request, redirect, session, flash
import sqlite3
from datetime import datetime, timedelta
from functools import wraps

app = Flask(__name__)
app.secret_key = 'bookstore123'

def init_db():
    conn = sqlite3.connect('bookstore.db')
    conn.execute('PRAGMA encoding = "UTF-8"')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password TEXT,
        is_admin INTEGER DEFAULT 0
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY,
        title TEXT,
        author TEXT,
        category TEXT,
        year INTEGER,
        price REAL,
        rent_price REAL,
        available INTEGER DEFAULT 1,
        description TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY,
        user_id INTEGER,
        book_id INTEGER,
        order_type TEXT,
        rent_end_date TEXT,
        created_at TEXT,
        notified INTEGER DEFAULT 0
    )''')
    
    try:
        c.execute('INSERT INTO users (username, password, is_admin) VALUES (?, ?, ?)',
                 ('admin', 'admin', 1))
        
        books = [
            ('Мастер и Маргарита', 'Михаил Булгаков', 'Классика', 1967, 450, 50, 1, 'Роман о любви и мистике'),
            ('1984', 'Джордж Оруэлл', 'Антиутопия', 1949, 380, 40, 1, 'Антиутопия о тоталитаризме'),
            ('Гарри Поттер', 'Дж. К. Роулинг', 'Фэнтези', 1997, 520, 55, 1, 'История о мальчике-волшебнике'),
            ('Преступление и наказание', 'Достоевский', 'Классика', 1866, 400, 45, 1, 'Психологический роман'),
            ('Война и мир', 'Лев Толстой', 'Классика', 1869, 650, 70, 1, 'Эпопея о войне 1812 года'),
            ('Властелин колец', 'Толкин', 'Фэнтези', 1954, 890, 90, 1, 'Эпическое фэнтези'),
            ('Маленький принц', 'Экзюпери', 'Сказка', 1943, 280, 30, 1, 'Философская сказка'),
        ]
        
        for book in books:
            c.execute('''INSERT INTO books (title, author, category, year, price, rent_price, available, description)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', book)
    except:
        pass
    
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect('bookstore.db')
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

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('is_admin'):
            return 'Доступ запрещен', 403
        return f(*args, **kwargs)
    return decorated

@app.route('/')
def index():
    db = get_db()
    
    category = request.args.get('category', '')
    author = request.args.get('author', '')
    year = request.args.get('year', '')
    sort = request.args.get('sort', 'title')
    
    query = 'SELECT * FROM books WHERE available = 1'
    params = []
    
    if category:
        query += ' AND category = ?'
        params.append(category)
    if author:
        query += ' AND author LIKE ?'
        params.append(f'%{author}%')
    if year:
        query += ' AND year = ?'
        params.append(int(year))
    
    if sort == 'year':
        query += ' ORDER BY year DESC'
    elif sort == 'author':
        query += ' ORDER BY author'
    elif sort == 'price':
        query += ' ORDER BY price'
    else:
        query += ' ORDER BY title'
    
    books = db.execute(query, params).fetchall()
    categories = db.execute('SELECT DISTINCT category FROM books ORDER BY category').fetchall()
    authors = db.execute('SELECT DISTINCT author FROM books ORDER BY author').fetchall()
    years = db.execute('SELECT DISTINCT year FROM books ORDER BY year DESC').fetchall()
    
    db.close()
    return render_template('index.html', books=books, categories=categories, 
                          authors=authors, years=years,
                          current_category=category, current_author=author, 
                          current_year=year, current_sort=sort)

@app.route('/book/<int:id>')
def book_detail(id):
    db = get_db()
    book = db.execute('SELECT * FROM books WHERE id = ?', (id,)).fetchone()
    db.close()
    if not book:
        return 'Книга не найдена', 404
    return render_template('book.html', book=book)

@app.route('/book/<int:id>/buy')
@login_required
def buy_book(id):
    db = get_db()
    db.execute('''INSERT INTO orders (user_id, book_id, order_type, created_at)
                 VALUES (?, ?, 'buy', ?)''',
              (session['user_id'], id, datetime.now().strftime('%Y-%m-%d %H:%M')))
    db.commit()
    db.close()
    flash('Книга куплена!')
    return redirect('/my_orders')

@app.route('/book/<int:id>/rent', methods=['POST'])
@login_required
def rent_book(id):
    period = request.form.get('period', '14')
    days = int(period)
    end_date = (datetime.now() + timedelta(days=days)).strftime('%Y-%m-%d')
    
    db = get_db()
    db.execute('''INSERT INTO orders (user_id, book_id, order_type, rent_end_date, created_at)
                 VALUES (?, ?, 'rent', ?, ?)''',
              (session['user_id'], id, end_date, datetime.now().strftime('%Y-%m-%d %H:%M')))
    db.commit()
    db.close()
    flash('Книга арендована до ' + end_date)
    return redirect('/my_orders')

@app.route('/my_orders')
@login_required
def my_orders():
    db = get_db()
    orders = db.execute('''
        SELECT o.*, b.title, b.author, b.price, b.rent_price FROM orders o
        JOIN books b ON o.book_id = b.id
        WHERE o.user_id = ?
        ORDER BY o.created_at DESC
    ''', (session['user_id'],)).fetchall()
    db.close()
    return render_template('orders.html', orders=orders)

@app.route('/admin')
@login_required
@admin_required
def admin_panel():
    db = get_db()
    books = db.execute('SELECT * FROM books ORDER BY id DESC').fetchall()
    
    today = datetime.now().strftime('%Y-%m-%d')
    soon = (datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d')
    
    expiring = db.execute('''
        SELECT o.*, b.title, u.username FROM orders o
        JOIN books b ON o.book_id = b.id
        JOIN users u ON o.user_id = u.id
        WHERE o.order_type = 'rent' AND o.rent_end_date BETWEEN ? AND ? AND o.notified = 0
    ''', (today, soon)).fetchall()
    
    db.close()
    return render_template('admin.html', books=books, expiring=expiring)

@app.route('/admin/book/new', methods=['GET', 'POST'])
@login_required
@admin_required
def add_book():
    if request.method == 'POST':
        db = get_db()
        db.execute('''INSERT INTO books (title, author, category, year, price, rent_price, available, description)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                  (request.form['title'], request.form['author'], request.form['category'],
                   int(request.form['year']), float(request.form['price']), 
                   float(request.form['rent_price']), 1, request.form['description']))
        db.commit()
        db.close()
        flash('Книга добавлена!')
        return redirect('/admin')
    return render_template('book_form.html')

@app.route('/admin/book/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_book(id):
    db = get_db()
    book = db.execute('SELECT * FROM books WHERE id = ?', (id,)).fetchone()
    
    if request.method == 'POST':
        db.execute('''UPDATE books SET title=?, author=?, category=?, year=?, 
                     price=?, rent_price=?, available=?, description=? WHERE id=?''',
                  (request.form['title'], request.form['author'], request.form['category'],
                   int(request.form['year']), float(request.form['price']),
                   float(request.form['rent_price']), 
                   1 if request.form.get('available') else 0,
                   request.form['description'], id))
        db.commit()
        db.close()
        flash('Книга обновлена!')
        return redirect('/admin')
    
    db.close()
    return render_template('book_form.html', book=book)

@app.route('/admin/book/<int:id>/delete')
@login_required
@admin_required
def delete_book(id):
    db = get_db()
    db.execute('DELETE FROM books WHERE id = ?', (id,))
    db.commit()
    db.close()
    flash('Книга удалена!')
    return redirect('/admin')

@app.route('/admin/notify/<int:order_id>')
@login_required
@admin_required
def notify_user(order_id):
    db = get_db()
    db.execute('UPDATE orders SET notified = 1 WHERE id = ?', (order_id,))
    db.commit()
    db.close()
    flash('Уведомлено!')
    return redirect('/admin')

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
            session['is_admin'] = user['is_admin']
            return redirect('/')
        flash('Неверные данные')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5001)
