from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    groups = db.relationship('Group', secondary='user_group', backref='members')

class Group(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    reminders = db.relationship('Reminder', backref='group', lazy=True)

class Reminder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    date_time = db.Column(db.DateTime, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey('group.id'), nullable=True)
    is_completed = db.Column(db.Boolean, default=False)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)

# Association Table
user_group = db.Table('user_group',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id')),
    db.Column('group_id', db.Integer, db.ForeignKey('group.id'))
)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes
@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('landing.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Simple check (in production use hashing)
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email already exists.', 'danger')
            return redirect(url_for('register'))
            
        new_user = User(username=username, email=email, password=password) # TODO: Hash pwd
        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        return redirect(url_for('dashboard'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and user.password == password: # TODO: Check hash
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Login Unsuccessful. Please check email and password', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('home'))

@app.route('/dashboard')
@login_required
def dashboard():
    personal_reminders = Reminder.query.filter_by(created_by=current_user.id, group_id=None).order_by(Reminder.date_time).all()
    user_groups = current_user.groups
    
    # Get recent group reminders
    group_reminders = []
    if user_groups:
        group_ids = [g.id for g in user_groups]
        group_reminders = Reminder.query.filter(Reminder.group_id.in_(group_ids)).order_by(Reminder.date_time).all()

    return render_template('dashboard.html', 
                           personal_reminders=personal_reminders, 
                           groups=user_groups,
                           group_reminders=group_reminders,
                           user=current_user)

@app.route('/add_reminder', methods=['POST'])
@login_required
def add_reminder():
    title = request.form.get('title')
    date_str = request.form.get('date')
    time_str = request.form.get('time')
    group_id = request.form.get('group_id') # Optional
    req_lat = request.form.get('latitude')
    req_lng = request.form.get('longitude')
    
    if not title or not date_str or not time_str:
        flash('Please fill required fields', 'warning')
        return redirect(url_for('dashboard'))

    dt_obj = datetime.strptime(f"{date_str} {time_str}", '%Y-%m-%d %H:%M')
    
    lat = float(req_lat) if req_lat else None
    lng = float(req_lng) if req_lng else None

    new_reminder = Reminder(
        title=title,
        date_time=dt_obj,
        created_by=current_user.id,
        group_id=int(group_id) if group_id and group_id != 'None' else None,
        latitude=lat,
        longitude=lng
    )
    db.session.add(new_reminder)
    db.session.commit()
    flash('Reminder Added!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/create_group', methods=['POST'])
@login_required
def create_group():
    name = request.form.get('name')
    if name:
        new_group = Group(name=name, created_by=current_user.id)
        new_group.members.append(current_user)
        db.session.add(new_group)
        db.session.commit()
        flash(f'Group "{name}" created!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/join_group', methods=['POST'])
@login_required
def join_group():
    # Simplification: In a real app we'd use codes or invites. 
    # Here, we might just list all groups or simplify.
    # For MVP, let's say we join by exact Name
    group_name = request.form.get('group_name')
    group = Group.query.filter_by(name=group_name).first()
    if group:
        if current_user not in group.members:
            group.members.append(current_user)
            db.session.commit()
            flash(f'Joined group {group.name}', 'success')
        else:
            flash('Already a member', 'info')
    else:
        flash('Group not found', 'danger')
    return redirect(url_for('dashboard'))

@app.route('/toggle_complete/<int:reminder_id>')
@login_required
def toggle_complete(reminder_id):
    reminder = Reminder.query.get_or_404(reminder_id)
    # Check if user is authorized (creator or group member)
    if reminder.created_by == current_user.id or (reminder.group and current_user in reminder.group.members):
        reminder.is_completed = not reminder.is_completed
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/delete_reminder/<int:reminder_id>')
@login_required
def delete_reminder(reminder_id):
    reminder = Reminder.query.get_or_404(reminder_id)
    # Allow deletion if user is creator OR user is the creator of the group
    is_group_owner = reminder.group and reminder.group.created_by == current_user.id
    
    if reminder.created_by == current_user.id or is_group_owner:
        db.session.delete(reminder)
        db.session.commit()
        flash('Reminder deleted', 'info')
    else:
        flash('You can only delete reminders you created or manage', 'danger')
    return redirect(url_for('dashboard'))

@app.route('/delete_group/<int:group_id>')
@login_required
def delete_group(group_id):
    group = Group.query.get_or_404(group_id)
    if group.created_by == current_user.id:
        # Delete group (cascading delete for reminders would be ideal, but manual for safety here)
        Reminder.query.filter_by(group_id=group.id).delete()
        # Remove associations
        db.session.execute(user_group.delete().where(user_group.c.group_id == group.id))
        db.session.delete(group)
        db.session.commit()
        flash(f'Group "{group.name}" deleted', 'info')
    else:
        flash('Only the group creator can delete this group', 'danger')
    return redirect(url_for('dashboard'))

@app.route('/api/reminders')
@login_required
def get_reminders():
    # Fetch all incomplete reminders
    personal = Reminder.query.filter_by(created_by=current_user.id, group_id=None, is_completed=False).all()
    
    group_ids = [g.id for g in current_user.groups]
    group_reminders = []
    if group_ids:
        group_reminders = Reminder.query.filter(Reminder.group_id.in_(group_ids), Reminder.is_completed==False).all()
    
    all_reminders = personal + group_reminders
    
    reminder_list = []
    for r in all_reminders:
        reminder_list.append({
            'id': r.id,
            'title': r.title,
            'date_time': r.date_time.isoformat(),
            'group': r.group.name if r.group else 'Personal',
            'latitude': r.latitude,
            'longitude': r.longitude
        })
    
    return jsonify(reminder_list)

# Application initialization
if __name__ == '__main__':
    if not os.path.exists('site.db'):
        with app.app_context():
            db.create_all()
    app.run(debug=True, port=5000)
