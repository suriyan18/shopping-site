from flask import Flask, render_template, request, redirect, session, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import json
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SECRET_KEY'] = 'lumina-secret-key-2024'
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

# Ensure upload folder exists
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

db = SQLAlchemy(app)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


# ─── Models ────────────────────────────────────────────────────────────────────

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(150), unique=True)
    password = db.Column(db.String(200))
    is_admin = db.Column(db.Boolean, default=False)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    category = db.Column(db.String(50), default='General')
    description = db.Column(db.String(300))
    price = db.Column(db.Float)
    image = db.Column(db.String(300))
    sizes = db.Column(db.String(100))
    stock = db.Column(db.Integer, default=10)


class Order(db.Model):
    id = db.Column(db.String(20), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    items_json = db.Column(db.Text)   # JSON list of {id, name, price, qty}
    total = db.Column(db.Float)
    address = db.Column(db.String(500))
    phone_number = db.Column(db.String(20))
    status = db.Column(db.String(50), default='Confirmed')
    payment_status = db.Column(db.String(50), default='Completed')
    payment_method = db.Column(db.String(50), default='Card')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    delivered_at = db.Column(db.DateTime)

    @property
    def items(self):
        return json.loads(self.items_json or '[]')

    @property
    def items_summary(self):
        parts = []
        for i in self.items:
            if 'size' in i and i['size']:
                parts.append(f"{i['name']} ({i['size']}) x{i['qty']}")
            else:
                parts.append(f"{i['name']} x{i['qty']}")
        return ', '.join(parts)


class Return(db.Model):
    id = db.Column(db.String(20), primary_key=True)
    order_id = db.Column(db.String(20))
    product_name = db.Column(db.String(150))
    reason = db.Column(db.String(300))
    category = db.Column(db.String(100))
    status = db.Column(db.String(50), default='Pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'))
    qty = db.Column(db.Integer, default=1)
    size = db.Column(db.String(50))
    
    product = db.relationship('Product', backref='cart_items')


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    message = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ─── Helpers ───────────────────────────────────────────────────────────────────

def categorize_return(reason):
    reason_lower = reason.lower()
    if 'damage' in reason_lower or 'broken' in reason_lower:
        return 'Damaged - Repair'
    elif 'size' in reason_lower or 'fit' in reason_lower:
        return 'Resell - Size Issue'
    elif 'not like' in reason_lower or 'preference' in reason_lower:
        return 'Resell - Preference'
    else:
        return 'General Return'


def short_id():
    import uuid
    return uuid.uuid4().hex[:8]


def get_cart():
    user_id = session.get('user_id')
    if not user_id:
        return []
    items = CartItem.query.filter_by(user_id=user_id).all()
    # Format for template parity
    cart_list = []
    for item in items:
        cart_list.append({
            'id': item.product_id,
            'name': item.product.name,
            'price': item.product.price,
            'image': item.product.image,
            'qty': item.qty,
            'size': item.size
        })
    return cart_list


def get_cart_total():
    user_id = session.get('user_id')
    if not user_id:
        return 0
    items = CartItem.query.filter_by(user_id=user_id).all()
    return sum(item.product.price * item.qty for item in items)


def seed_products():
    # Only seed if database is empty
    if Product.query.count() == 0:
        products = [
            Product(name='Traditional Banarasi Silk Saree', category='Saree',
                    description='Exquisite hand-woven silk saree with rich zari border and floral motifs.',
                    price=4500.0, image='silk_saree.jpg'),
            Product(name='Designer Cotton Kurti', category='Kurthi',
                    description='Comfortable and stylish daily wear cotton kurti with elegant embroidery.',
                    price=899.0, image='cotton_kurti.jpg'),
            Product(name='Heavily Embroidered Lehenga', category='Lehenga',
                    description='Stunning party wear lehenga choli set with intricate bead work.',
                    price=12000.0, image='lehenga.jpg'),
            Product(name='Kanchipuram Pattu Saree', category='Saree',
                    description='Traditional golden silk saree perfect for weddings and festive occasions.',
                    price=7500.0, image='silk_saree.jpg'),
            Product(name='Floral Print Georgette Kurti', category='Kurthi',
                    description='Lightweight and breezy georgette kurti with vibrant summer prints.',
                    price=1299.0, image='cotton_kurti.jpg'),
            Product(name='Mirror Work Chanderi Kurti', category='Kurthi',
                    description='Elegant Chanderi silk kurti featuring beautiful Rajasthani mirror work.',
                    price=2499.0, image='cotton_kurti.jpg'),
            Product(name='Simple Linen Saree', category='Saree',
                    description='Sophisticated linen saree with a modern minimalist aesthetic.',
                    price=1800.0, image='silk_saree.jpg'),
            Product(name='Hand-Painted Kalamkari Kurti', category='Kurthi',
                    description='Artistic hand-painted kurti with traditional mythological patterns.',
                    price=3200.0, image='cotton_kurti.jpg'),
        ]
        db.session.bulk_save_objects(products)
        db.session.commit()


def seed_admin():
    if not User.query.filter_by(is_admin=True).first():
        admin = User(name='Admin', email='admin@lumina.com',
                     password=generate_password_hash('admin123'), is_admin=True)
        db.session.add(admin)
        db.session.commit()


# ─── Public Routes ──────────────────────────────────────────────────────────────

@app.route('/')
def home():
    products = Product.query.all()
    return render_template('products.html', products=products)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email, is_admin=False).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['user_name'] = user.name
            return redirect('/')
        flash('Invalid email or password.', 'error')
    return render_template('login.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'error')
        else:
            user = User(name=name, email=email,
                        password=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            session['user_id'] = user.id
            session['user_name'] = user.name
            return redirect('/')
    return render_template('signup.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')


# ─── Cart Routes ───────────────────────────────────────────────────────────────

@app.route('/cart/add/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    if 'user_id' not in session:
        return redirect('/login')
    
    user_id = session['user_id']
    product = Product.query.get_or_404(product_id)
    if product.stock <= 0:
        flash(f'Sorry, {product.name} is out of stock.', 'error')
        return redirect('/')
        
    size = request.form.get('size')
    
    # Check if item already in database cart
    cart_item = CartItem.query.filter_by(user_id=user_id, product_id=product_id, size=size).first()
    
    if cart_item:
        if cart_item.qty >= product.stock:
            flash(f'Cannot add more of {product.name}. Only {product.stock} in stock.', 'error')
            return redirect('/')
        cart_item.qty += 1
    else:
        cart_item = CartItem(user_id=user_id, product_id=product_id, size=size, qty=1)
        db.session.add(cart_item)
        
    db.session.commit()
    return redirect('/')


@app.route('/cart')
def cart():
    if 'user_id' not in session:
        return redirect('/login')
    items = get_cart()
    total = get_cart_total()
    return render_template('cart.html', items=items, total=total)


@app.route('/cart/remove/<int:product_id>', methods=['POST'])
def remove_from_cart(product_id):
    if 'user_id' not in session:
        return redirect('/login')
    
    # Simple removal for now - removes the first match or all sizes if product_id matches
    # In a more complex app, we'd pass the CartItem ID
    user_id = session['user_id']
    items = CartItem.query.filter_by(user_id=user_id, product_id=product_id).all()
    for item in items:
        db.session.delete(item)
    db.session.commit()
    return redirect('/cart')


@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if 'user_id' not in session:
        return redirect('/login')
    
    items = get_cart()
    total = get_cart_total()
    
    if not items:
        return redirect('/cart')
        
    if request.method == 'POST':
        user_id = session['user_id']
        payment_method = request.form.get('payment_method', 'Card')
        
        # Save order
        order = Order(
            id=short_id(),
            user_id=user_id,
            items_json=json.dumps(items),
            total=total,
            payment_method=payment_method,
            address=request.form.get('address', 'Not Provided'),
            phone_number=request.form.get('phone_number', 'Not Provided')
        )
        
        # Update stock and clear cart
        cart_items = CartItem.query.filter_by(user_id=user_id).all()
        for item in cart_items:
            prod = Product.query.get(item.product_id)
            if prod and prod.stock >= item.qty:
                prod.stock -= item.qty
            db.session.delete(item)
        
        db.session.add(order)
        
        # Add Notification for Customer
        notif = Notification(
            user_id=user_id,
            message=f"Your order {order.id} has been placed! We will notify you once it's delivered. (Phone: {order.phone_number})"
        )
        db.session.add(notif)
        
        db.session.commit()
        session.pop('last_order_id', None)
        session['last_order_id'] = order.id
        return redirect('/order-success')
        
    return render_template('checkout.html', items=items, total=total)


@app.route('/order-success')
def order_success():
    order_id = session.get('last_order_id', '')
    return render_template('order_success.html', order_id=order_id)


@app.route('/orders')
def user_orders():
    if 'user_id' not in session:
        return redirect('/login')
    orders = Order.query.filter_by(user_id=session['user_id']).order_by(Order.created_at.desc()).all()
    # Add now to template context for date comparison
    return render_template('user_orders.html', orders=orders, now=datetime.utcnow())


@app.route('/messages')
def user_messages():
    if 'user_id' not in session:
        return redirect('/login')
    notifs = Notification.query.filter_by(user_id=session['user_id']).order_by(Notification.created_at.desc()).all()
    return render_template('messages.html', notifications=notifs)


@app.route('/return/<string:order_id>', methods=['GET', 'POST'])
def return_product(order_id):
    order = Order.query.get_or_404(order_id)
    if request.method == 'POST':
        reason = request.form['reason']
        product_name = request.form.get('product_name', 'Unknown Product')
        category = categorize_return(reason)
        ret = Return(id=short_id(), order_id=order_id, product_name=product_name,
                     reason=reason, category=category)
        db.session.add(ret)
        db.session.commit()
        flash(f'Return submitted successfully! It has been categorised as: {category}', 'success')
        return redirect('/')
    return render_template('return.html', order=order)


# ─── Admin Auth ────────────────────────────────────────────────────────────────

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email, is_admin=True).first()
        if user and check_password_hash(user.password, password):
            session['admin_id'] = user.id
            return redirect('/admin/dashboard')
        flash('Invalid admin credentials.', 'error')
    return render_template('admin_login.html')


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    return redirect('/admin/login')


def admin_required():
    return 'admin_id' not in session


# ─── Admin Routes ──────────────────────────────────────────────────────────────

@app.route('/admin')
@app.route('/admin/dashboard')
def admin_dashboard():
    if admin_required():
        return redirect('/admin/login')
    total_products = Product.query.count()
    total_orders = Order.query.count()
    total_returns = Return.query.count()
    revenue = db.session.query(db.func.sum(Order.total)).scalar() or 0
    
    # Monthly Revenue Breakdown
    monthly_stats = db.session.query(
        db.func.strftime('%Y-%m', Order.created_at).label('month'),
        db.func.sum(Order.total).label('revenue')
    ).group_by('month').order_by(db.desc('month')).all()
    
    return render_template('admin.html', section='dashboard',
                           total_products=total_products,
                           total_orders=total_orders,
                           total_returns=total_returns,
                           revenue=revenue,
                           monthly_stats=monthly_stats)


@app.route('/admin/products')
def admin_products():
    if admin_required():
        return redirect('/admin/login')
    products = Product.query.all()
    return render_template('admin_products.html', section='products', products=products)


@app.route('/admin/product/delete/<int:product_id>', methods=['POST'])
def delete_product(product_id):
    if admin_required():
        return redirect('/admin/login')
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    return redirect('/admin/products')


from PIL import Image

@app.route('/admin/add', methods=['GET', 'POST'])
def add_product():
    if admin_required():
        return redirect('/admin/login')
    if request.method == 'POST':
        # Handle Image Upload
        image_filename = ''
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '' and allowed_file(file.filename):
                try:
                    # Server-side dimension check
                    img = Image.open(file)
                    width, height = img.size
                    # Aspect ratio check removed per user request
                    # Only keeping minimum size for quality
                    if width < 800 or height < 800:
                        flash(f'Error: Image is too small. Minimum size is 800x800px. Your image is {width}x{height}.', 'error')
                        return redirect(url_for('add_product'))

                    # Reset file pointer after reading
                    file.seek(0)
                except Exception as e:
                    flash(f'Error: Invalid image file. {str(e)}', 'error')
                    return redirect(url_for('add_product'))

                filename = secure_filename(file.filename)
                # Add timestamp to filename to make it unique
                filename = f"{int(datetime.now().timestamp())}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image_filename = filename

        product = Product(
            name=request.form['name'],
            category='General',
            description=request.form.get('description', ''),
            price=float(request.form['price']),
            image=image_filename,
            sizes=request.form.get('sizes', ''),
            stock=int(request.form.get('stock', 10))
        )
        db.session.add(product)
        db.session.commit()
        return redirect('/admin/products')
    return render_template('add_product.html', section='products')


@app.route('/admin/orders')
def admin_orders():
    if admin_required():
        return redirect('/admin/login')
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin_orders.html', section='orders', orders=orders)


@app.route('/admin/order/update/<string:order_id>/<string:status>', methods=['POST'])
def update_order_status(order_id, status):
    if admin_required():
        return redirect('/admin/login')
    order = Order.query.get_or_404(order_id)
    order.status = status
    if status == 'Delivered':
        order.delivered_at = datetime.utcnow()
        # Add Notification for Customer
        notif = Notification(
            user_id=order.user_id,
            message=f"Your order {order_id} is confirmed and has been delivered! You have 3 days to initiate a return if needed."
        )
        db.session.add(notif)
    db.session.commit()
    flash(f'Order {order_id} has been marked as {status}.', 'success')
    return redirect('/admin/orders')


@app.route('/admin/returns')
def admin_returns():
    if admin_required():
        return redirect('/admin/login')
    returns = Return.query.order_by(Return.created_at.desc()).all()
    # Group by category for summary cards
    category_counts = {}
    for r in returns:
        category_counts[r.category] = category_counts.get(r.category, 0) + 1
    return render_template('admin_returns.html', section='returns',
                           returns=returns, category_counts=category_counts)


@app.route('/admin/return/update/<string:return_id>/<string:status>', methods=['POST'])
def update_return_status(return_id, status):
    if admin_required():
        return redirect('/admin/login')
    ret = Return.query.get_or_404(return_id)
    ret.status = status
    db.session.commit()
    flash(f'Return {return_id} has been {status}.', 'success')
    return redirect('/admin/returns')


@app.route('/admin/reset-revenue', methods=['POST'])
def reset_revenue():
    if admin_required():
        return redirect('/admin/login')
    # Clear both orders and returns for a clean slate as discussed
    Order.query.delete()
    Return.query.delete()
    db.session.commit()
    flash('Dashboard statistics have been reset.', 'success')
    return redirect('/admin/dashboard')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_products()
        seed_admin()
    app.run(debug=True)

