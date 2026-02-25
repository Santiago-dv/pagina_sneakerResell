from flask import Blueprint, render_template, request, redirect, url_for
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from .models import User, Sneaker, Message
from . import db
import os
from werkzeug.utils import secure_filename

routes = Blueprint('routes', __name__)

@routes.route('/')
def home():
    sneakers = Sneaker.query.all()
    return render_template('home.html', sneakers=sneakers)

@routes.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])
        user = User(username=username, email=email, password=password)
        db.session.add(user)
        db.session.commit()
        return redirect(url_for('routes.login'))
    return render_template('register.html')

@routes.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('routes.home'))
        else:
            error = 'Email o contraseña incorrectos'
    return render_template('login.html', error=error)

@routes.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('routes.home'))

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@routes.route('/sell', methods=['GET', 'POST'])
@login_required
def sell():
    if request.method == 'POST':
        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                upload_folder = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
                file.save(os.path.join(upload_folder, filename))
                image_filename = filename

        sneaker = Sneaker(
            brand=request.form['brand'],
            model=request.form['model'],
            size=float(request.form['size']),
            price=float(request.form['price']),
            condition=request.form['condition'],
            description=request.form.get('description', ''),
            image=image_filename,
            user_id=current_user.id
        )
        db.session.add(sneaker)
        db.session.commit()
        return redirect(url_for('routes.home'))

    return render_template('sell.html')

@routes.route('/sneaker/<int:sneaker_id>')
def sneaker_detail(sneaker_id):
    sneaker = Sneaker.query.get_or_404(sneaker_id)
    return render_template('sneaker_detail.html', sneaker=sneaker)

@routes.route('/sneaker/<int:sneaker_id>/contact', methods=['POST'])
@login_required
def contact_seller(sneaker_id):
    sneaker = Sneaker.query.get_or_404(sneaker_id)
    body = request.form['body']
    message = Message(
        body=body,
        sender_id=current_user.id,
        receiver_id=sneaker.user_id,
        sneaker_id=sneaker.id
    )
    db.session.add(message)
    db.session.commit()
    return redirect(url_for('routes.inbox'))

@routes.route('/inbox')
@login_required
def inbox():
    received = Message.query.filter_by(receiver_id=current_user.id).all()
    sent = Message.query.filter_by(sender_id=current_user.id).all()
    return render_template('inbox.html', received=received, sent=sent)

@routes.route('/chat')
@login_required
def chat_page():
    return render_template('chat.html')

@routes.route('/chat', methods=['POST'])
@login_required
def chat():
    import json
    import ollama
    try:
        data = request.get_json()
        user_message = data.get('message', '')

        sneakers = Sneaker.query.all()
        catalogo = "\n".join([
            f"- {s.brand} {s.model}, Talla: {s.size}, Precio: ${s.price}, Condición: {s.condition}"
            for s in sneakers
        ])

        response = ollama.chat(
            model='llama3.2',
            messages=[
                {
                    'role': 'system',
                    'content': f"""Eres un asistente experto en sneakers para una página de reventa llamada SneakerResell.
Tu trabajo es ayudar a los compradores a encontrar el zapato perfecto según sus preferencias.
Este es el catálogo actual disponible:
{catalogo}
Responde siempre en español, sé amigable y recomienda zapatos del catálogo cuando sea posible."""
                },
                {
                    'role': 'user',
                    'content': user_message
                }
            ]
        )

        reply = response['message']['content']
        return json.dumps({"reply": reply})

    except Exception as e:
        print("ERROR:", str(e))
        return json.dumps({"reply": f"Error: {str(e)}"})