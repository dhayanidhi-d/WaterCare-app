"""Califnco WaterCare - simple all-in-one Flask demo application.
Run: pip install -r requirements.txt && python app.py
Demo accounts: customer@demo.com / demo123; dealer@demo.com / demo123; admin@demo.com / admin123
"""
import os, sqlite3, secrets, random, json, urllib.parse
from datetime import datetime, date
from functools import wraps
from flask import Flask, g, request, redirect, url_for, session, flash, render_template_string, jsonify, Response
from werkzeug.security import generate_password_hash, check_password_hash

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))
except ImportError:
    pass
BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.getenv('DATABASE_PATH', '/tmp/califnco.db' if os.getenv('VERCEL') else os.path.join(BASE, 'califnco.db'))
app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'califnco-demo-change-this-secret')

CATEGORIES = ['Water Purifiers','Water Dispensers','Booster Pumps','RO Membranes','Sediment Filters','Carbon Filters','UV Lamps','Spare Parts']
BRANDS = ['AquaPure','BlueDrop','HydroMax','PureFlow','ClearWave']
PRODUCT_NAMES = {
 'Water Purifiers':['RO+UV Smart Purifier','Copper Alkaline RO','Under-Sink RO System','Wall Mount RO Purifier','7 Stage Mineral RO','UV UF Compact Purifier','Stainless Steel RO System','Smart TDS Controller'],
 'Water Dispensers':['Hot & Cold Water Dispenser','Bottom Load Dispenser','Tabletop Water Dispenser','Stainless Steel Dispenser'],
 'Booster Pumps':['RO Booster Pump 75 GPD','High Pressure Pump 100 GPD','Silent Booster Pump','Diaphragm Pump'],
 'RO Membranes':['RO Membrane 75 GPD','RO Membrane 100 GPD','Commercial Membrane 300 GPD','High Rejection Membrane'],
 'Sediment Filters':['PP Sediment Filter 10 inch','Spun Filter Cartridge','Big Blue Sediment Filter'],
 'Carbon Filters':['Activated Carbon Filter','GAC Inline Filter','CTO Carbon Block Filter'],
 'UV Lamps':['UV Lamp 11W','UV Lamp 16W','Quartz Sleeve Assembly'],
 'Spare Parts':['RO Faucet Chrome','Flow Restrictor 300 ml','Auto Shut Off Valve','SMPS Power Adapter','TDS Meter Digital','Filter Housing Set']}

def db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row
    return g.db
@app.teardown_appcontext
def close_db(_=None):
    conn=g.pop('db',None)
    if conn: conn.close()

def init_db():
    con=sqlite3.connect(DB); c=con.cursor()
    c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,email TEXT UNIQUE,password TEXT,role TEXT,status TEXT DEFAULT 'approved',phone TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,category TEXT,brand TEXT,price REAL,wholesale REAL,description TEXT,stock INTEGER);
    CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,user_id INTEGER,customer TEXT,total REAL,status TEXT,payment TEXT,items TEXT,address TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,name TEXT,phone TEXT,address TEXT,service TEXT,slot TEXT,status TEXT DEFAULT 'New');
    CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,message TEXT,created TEXT,seen INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS automation(id INTEGER PRIMARY KEY AUTOINCREMENT,product_id INTEGER,caption TEXT,image_path TEXT,status TEXT,created TEXT);''')
    users=[('Demo Customer','customer@demo.com','demo123','Customer','approved','9876543210'),('Demo Dealer','dealer@demo.com','demo123','Dealer','approved','9876543211'),('Administrator','admin@demo.com','admin123','Admin','approved','9876543212')]
    for u in users:
        c.execute('INSERT OR IGNORE INTO users(name,email,password,role,status,phone) VALUES(?,?,?,?,?,?)',u)
    count=c.execute('SELECT COUNT(*) FROM products').fetchone()[0]
    if count==0:
        rows=[]
        for cat,names in PRODUCT_NAMES.items():
            for i in range(1, max(8, len(names)*2)+1):
                base=names[(i-1)%len(names)]; name=f'{BRANDS[(i-1)%len(BRANDS)]} {base}'
                price=round(random.randint(350,22000)/10)*10
                rows.append((name,cat,BRANDS[(i-1)%len(BRANDS)],price,round(price*.72,2),f'Reliable {cat.lower()} product with quality-tested components, easy installation and dependable performance.',random.randint(8,80)))
        c.executemany('INSERT INTO products(name,category,brand,price,wholesale,description,stock) VALUES(?,?,?,?,?,?,?)',rows)
    # Upgrade legacy demo plaintext passwords to salted hashes on first database initialization.
    for uid,pwd in c.execute('SELECT id,password FROM users').fetchall():
        if pwd and not str(pwd).startswith('pbkdf2:') and not str(pwd).startswith('scrypt:'):
            c.execute('UPDATE users SET password=? WHERE id=?',(generate_password_hash(pwd),uid))
    con.commit(); con.close()

STYLE='''*{box-sizing:border-box}body{margin:0;font:15px Inter,system-ui,Arial;background:#f4f7fb;color:#17243b}a{color:inherit;text-decoration:none}.top{background:#102747;color:white;padding:15px max(5%,calc((100% - 1180px)/2));display:flex;align-items:center;justify-content:space-between;gap:15px;flex-wrap:wrap}.logo{font-size:22px;font-weight:850;letter-spacing:.3px}.logo span{color:#36c6bd}.nav{display:flex;gap:16px;align-items:center;flex-wrap:wrap;font-size:14px}.wrap{max-width:1180px;margin:28px auto;padding:0 18px}.hero{background:linear-gradient(115deg,#10375e,#147f91);color:white;border-radius:22px;padding:34px;display:flex;justify-content:space-between;gap:20px;align-items:center}.hero h1{font-size:34px;margin:0 0 10px}.muted{color:#6b7890}.hero p{max-width:560px;color:#e1f5f7}.btn{border:0;background:#087e8b;color:white;padding:10px 15px;border-radius:10px;cursor:pointer;font-weight:700;display:inline-block}.btn.alt{background:#e8f3f6;color:#075a69}.btn.dark{background:#183451}.btn.red{background:#b83a48}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:17px;margin:20px 0}.product,.panel{background:white;border:1px solid #e4eaf1;border-radius:16px;padding:16px;box-shadow:0 5px 18px #1a35550a}.product img{width:100%;height:150px;object-fit:contain;background:#f0f7f8;border-radius:12px}.product h3{font-size:16px;min-height:42px}.price{font-size:19px;font-weight:800;color:#087e8b}.tag{font-size:12px;background:#e8f6f5;color:#087e8b;padding:5px 8px;border-radius:20px}.row{display:flex;gap:12px;align-items:center;flex-wrap:wrap}.between{justify-content:space-between}.field{width:100%;padding:11px;border:1px solid #d5deea;border-radius:9px;margin:6px 0 13px;font:inherit}.form{max-width:520px;margin:25px auto}.table{width:100%;border-collapse:collapse;background:white;border-radius:12px;overflow:hidden}.table th,.table td{text-align:left;padding:12px;border-bottom:1px solid #e8edf2;font-size:14px}.table th{background:#edf3f8}.pill{padding:5px 9px;border-radius:20px;background:#fff2d9;color:#805500;font-size:12px}.notice{padding:12px;background:#e8f6f0;border-radius:10px;margin:10px 0}.foot{text-align:center;color:#8592a6;padding:35px}.search{display:flex;gap:8px;max-width:500px}.search input{flex:1}.stat{font-size:27px;font-weight:850}.small{font-size:13px}.actions form{display:inline-block}@media(max-width:650px){.hero{padding:24px;display:block}.hero h1{font-size:27px}.nav{gap:10px}.table{display:block;overflow-x:auto}.wrap{margin:18px auto}}'''

BASE_HTML='''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="manifest" href="/manifest.json"><meta name="theme-color" content="#102747"><title>{{title}} | Califnco WaterCare</title><style>'''+STYLE+'''</style></head><body><header class="top"><a class="logo" href="{{url_for('home')}}">Califnco <span>WaterCare</span></a><nav class="nav"><a href="{{url_for('home')}}">Home</a><a href="{{url_for('catalog')}}">Products</a>{% if user %}<a href="{{url_for('orders')}}">My Orders</a><a href="{{url_for('service')}}">Service</a><a href="{{url_for('extended.profile')}}">Profile</a><a href="{{url_for('notifications')}}">Alerts</a>{% if user.role=='Admin' %}<a href="{{url_for('admin')}}">Admin</a>{% endif %}{% if user.role=='Dealer' %}<a href="{{url_for('dealer')}}">Dealer</a>{% endif %}<a href="{{url_for('logout')}}">Logout</a>{% else %}<a href="{{url_for('login')}}">Login</a>{% endif %}</nav></header><main class="wrap">{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="notice">{{m}}</div>{% endfor %}{% endwith %}{{body|safe}}</main><footer class="foot">Califnco WaterCare · Demo e-commerce application · Chennai, India</footer><script>if("serviceWorker" in navigator){navigator.serviceWorker.register("/service-worker.js").catch(()=>{});}</script></body></html>'''
def page(title, body, **ctx):
    return render_template_string(BASE_HTML,title=title,body=render_template_string(body,**ctx),user=current_user())
def current_user():
    if session.get('uid'): return db().execute('SELECT * FROM users WHERE id=?',(session['uid'],)).fetchone()
    return None
def login_required(fn):
    @wraps(fn)
    def inner(*a,**k):
        if not current_user(): flash('Please log in to continue.'); return redirect(url_for('login'))
        return fn(*a,**k)
    return inner
def role_required(role):
    def deco(fn):
        @wraps(fn)
        def inner(*a,**k):
            u=current_user()
            if not u or u['role']!=role: flash('You do not have permission to view that page.'); return redirect(url_for('home'))
            return fn(*a,**k)
        return inner
    return deco

def notify(uid,msg): db().execute('INSERT INTO notifications(user_id,message,created) VALUES(?,?,?)',(uid,msg,datetime.now().strftime('%d %b %Y %H:%M'))); db().commit()

@app.route('/')
def home():
    products=db().execute('SELECT * FROM products ORDER BY id LIMIT 8').fetchall()
    body='''<section class="hero"><div><span class="tag">PURE WATER · HEALTHY LIFE</span><h1>Better water starts here.</h1><p>Explore dependable water purifiers, filters, pumps and genuine replacement parts for every home and business.</p><a class="btn" href="{{url_for('catalog')}}">Explore 50+ products</a></div><div style="font-size:90px">💧</div></section><div class="row between" style="margin-top:30px"><div><h2>Popular products</h2><span class="muted">Quality essentials for clean water</span></div><a class="btn alt" href="{{url_for('catalog')}}">View all</a></div><div class="grid">{% for p in products %}<article class="product"><img src="{{url_for('product_image',pid=p.id)}}"><span class="tag">{{p.category}}</span><h3>{{p.name}}</h3><div class="price">₹{{'%.0f'|format(p.price)}}</div><p class="small muted">{{p.description[:78]}}...</p><a class="btn" href="{{url_for('product',pid=p.id)}}">View product</a></article>{% endfor %}</div><div class="grid"><div class="panel"><h3>🚚 Order tracking</h3><p class="muted">View order history and status updates.</p></div><div class="panel"><h3>🛠️ Service booking</h3><p class="muted">Book installation, repair or maintenance.</p></div><div class="panel"><h3>🤝 Dealer program</h3><p class="muted">Wholesale pricing and bulk ordering for approved dealers.</p></div></div>'''
    return page('Home',body,products=products)

@app.route('/catalog')
def catalog():
    q=request.args.get('q','').strip(); cat=request.args.get('category','')
    sql='SELECT * FROM products WHERE 1=1'; args=[]
    if q: sql+=' AND (name LIKE ? OR brand LIKE ?)'; args += [f'%{q}%',f'%{q}%']
    if cat: sql+=' AND category=?'; args.append(cat)
    products=db().execute(sql+' ORDER BY id',args).fetchall(); u=current_user();
    body='''<h1>Product catalog</h1><p class="muted">{{products|length}} matching items · 50+ products across all categories</p><form class="search"><input class="field" name="q" value="{{q}}" placeholder="Search purifiers, filters, pumps..."><button class="btn">Search</button></form><div class="row" style="margin:10px 0">{% for c in categories %}<a class="tag" href="{{url_for('catalog',category=c)}}">{{c}}</a>{% endfor %}<a class="tag" href="{{url_for('catalog')}}">All</a></div><div class="grid">{% for p in products %}<article class="product"><img src="{{url_for('product_image',pid=p.id)}}"><span class="tag">{{p.category}}</span><h3>{{p.name}}</h3><div class="price">₹{{'%.0f'|format(p.wholesale if user and user.role=='Dealer' else p.price)}}</div>{% if user and user.role=='Dealer' %}<p class="small muted">Dealer wholesale price</p>{% endif %}<a class="btn" href="{{url_for('product',pid=p.id)}}">Details & add</a></article>{% else %}<p>No products found.</p>{% endfor %}</div>'''
    return page('Catalog',body,products=products,q=q,categories=CATEGORIES,user=u)

@app.route('/product/<int:pid>')
def product(pid):
    p=db().execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone()
    if not p:return 'Product not found',404
    u=current_user(); price=p['wholesale'] if u and u['role']=='Dealer' else p['price']
    body='''<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr))"><div class="panel"><img style="width:100%;max-height:360px;object-fit:contain" src="{{url_for('product_image',pid=p.id)}}"></div><div class="panel"><span class="tag">{{p.category}}</span><h1>{{p.name}}</h1><p class="muted">{{p.description}}</p><div class="price">₹{{'%.0f'|format(price)}}</div><p class="small muted">In stock: {{p.stock}} · Brand: {{p.brand}}</p><form method="post" action="{{url_for('add_cart',pid=p.id)}}"><label>Quantity</label><input class="field" type="number" name="qty" value="1" min="1" max="{{p.stock}}"><button class="btn">Add to cart</button></form><p class="small muted">Secure demo checkout · Razorpay test mode can be configured</p></div></div>'''
    return page(p['name'],body,p=p,price=price)

@app.route('/product-image/<int:pid>.svg')
def product_image(pid):
    p=db().execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone()
    if not p:return '',404
    category=p['category']; icon='💧' if 'Purifier' in category else ('🚰' if 'Dispenser' in category else ('⚙️' if 'Pump' in category else '🧪'))
    safe=p['name'].replace('&','&amp;').replace('<','&lt;')[:32]
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="600" height="400"><defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="#e8f8fa"/><stop offset="1" stop-color="#c5e5eb"/></linearGradient></defs><rect width="100%" height="100%" rx="28" fill="url(#g)"/><circle cx="300" cy="170" r="105" fill="#fff" opacity=".8"/><text x="300" y="205" text-anchor="middle" font-size="112">{icon}</text><text x="300" y="330" text-anchor="middle" font-family="Arial" font-size="25" font-weight="bold" fill="#17445a">{safe}</text><text x="300" y="365" text-anchor="middle" font-family="Arial" font-size="15" fill="#43808c">CALIFNCO WATERCARE</text></svg>'''
    return Response(svg,mimetype='image/svg+xml')

@app.route('/cart/add/<int:pid>',methods=['POST'])
@login_required
def add_cart(pid):
    p=db().execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone(); qty=max(1,min(int(request.form.get('qty',1)),p['stock']))
    cart=session.get('cart',{}); cart[str(pid)]=cart.get(str(pid),0)+qty; session['cart']=cart; flash(f'{p["name"]} added to cart.'); return redirect(url_for('cart'))
@app.route('/cart')
@login_required
def cart():
    items=[]; total=0; u=current_user()
    for pid,qty in session.get('cart',{}).items():
        p=db().execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone()
        if p:
            price=p['wholesale'] if u['role']=='Dealer' else p['price']; subtotal=price*qty; total+=subtotal; items.append({'p':p,'qty':qty,'price':price,'subtotal':subtotal})
    body='''<h1>Your cart</h1>{% if items %}<table class="table"><tr><th>Product</th><th>Qty</th><th>Price</th><th>Total</th></tr>{% for i in items %}<tr><td>{{i.p.name}}</td><td>{{i.qty}}</td><td>₹{{'%.0f'|format(i.price)}}</td><td>₹{{'%.0f'|format(i.subtotal)}}</td></tr>{% endfor %}</table><h2 style="text-align:right">Total: ₹{{'%.0f'|format(total)}}</h2><form method="post" action="{{url_for('checkout')}}" class="panel"><h3>Delivery details</h3><input class="field" name="address" required placeholder="Full delivery address"><input class="field" name="phone" required placeholder="Mobile number"><label>Payment method</label><select class="field" name="payment"><option>Cash on Delivery (Demo)</option><option>Razorpay Test (Demo)</option></select><button class="btn">Place order</button></form>{% else %}<p>Your cart is empty.</p><a class="btn" href="{{url_for('catalog')}}">Browse products</a>{% endif %}'''
    return page('Cart',body,items=items,total=total)
@app.route('/checkout',methods=['POST'])
@login_required
def checkout():
    u=current_user(); cart=session.get('cart',{}); items=[]; total=0
    for pid,qty in cart.items():
        p=db().execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone()
        if p:
            price=p['wholesale'] if u['role']=='Dealer' else p['price']; items.append({'name':p['name'],'qty':qty,'price':price}); total+=price*qty
    if not items: flash('Your cart is empty.'); return redirect(url_for('catalog'))
    oid='CF'+datetime.now().strftime('%y%m%d')+secrets.token_hex(3).upper(); payment=request.form.get('payment','Cash on Delivery (Demo)')
    db().execute('INSERT INTO orders(id,user_id,customer,total,status,payment,items,address,created) VALUES(?,?,?,?,?,?,?,?,?)',(oid,u['id'],u['name'],total,'Confirmed',payment,json.dumps(items),request.form.get('address',''),datetime.now().strftime('%d %b %Y %H:%M'))); db().commit(); session['cart']={}; notify(u['id'],f'Order {oid} placed successfully.');
    for admin in db().execute("SELECT id FROM users WHERE role='Admin'").fetchall(): notify(admin['id'],f'New order {oid} received from {u["name"]}.')
    sync_order_integrations(oid,u,total,items,request.form.get('address',''))
    flash(f'Order placed! Your order ID is {oid}. Payment shown as demo/test flow.'); return redirect(url_for('orders'))
@app.route('/orders')
@login_required
def orders():
    u=current_user(); rows=db().execute('SELECT * FROM orders WHERE user_id=? ORDER BY created DESC',(u['id'],)).fetchall()
    body='''<h1>Order history</h1>{% if rows %}<table class="table"><tr><th>Order ID</th><th>Date</th><th>Items</th><th>Total</th><th>Status</th></tr>{% for o in rows %}<tr><td>{{o.id}}</td><td>{{o.created}}</td><td>{{o.items}}</td><td>₹{{'%.0f'|format(o.total)}}</td><td><span class="pill">{{o.status}}</span></td></tr>{% endfor %}</table>{% else %}<p>No orders yet.</p>{% endif %}'''
    return page('Orders',body,rows=rows)
@app.route('/service',methods=['GET','POST'])
@login_required
def service():
    u=current_user()
    if request.method=='POST':
        db().execute('INSERT INTO services(user_id,name,phone,address,service,slot) VALUES(?,?,?,?,?,?)',(u['id'],u['name'],request.form['phone'],request.form['address'],request.form['service'],request.form['slot'])); db().commit(); notify(u['id'],'Your service request has been submitted.'); flash('Service booking submitted.'); return redirect(url_for('service'))
    rows=db().execute('SELECT * FROM services WHERE user_id=? ORDER BY id DESC',(u['id'],)).fetchall()
    body='''<h1>Book a service</h1><form method="post" class="panel form"><label>Mobile number</label><input class="field" name="phone" required value="{{u.phone}}"><label>Address</label><textarea class="field" name="address" required placeholder="Service address"></textarea><label>Service required</label><select class="field" name="service"><option>Installation</option><option>Repair</option><option>Filter replacement</option><option>Annual maintenance</option></select><label>Preferred date & time</label><input class="field" type="datetime-local" name="slot" required><button class="btn">Book service</button></form><h2>My service requests</h2>{% for r in rows %}<div class="panel">{{r.service}} · {{r.slot}} <span class="pill">{{r.status}}</span></div>{% else %}<p class="muted">No service requests yet.</p>{% endfor %}'''
    return page('Service',body,u=u,rows=rows)

@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        u=db().execute('SELECT * FROM users WHERE email=?',(request.form['email'],)).fetchone()
        valid = bool(u and (check_password_hash(u['password'],request.form['password']) if str(u['password']).startswith(('pbkdf2:','scrypt:')) else u['password']==request.form['password']))
        if valid and u['status']=='approved': session.clear(); session['uid']=u['id']; return redirect(url_for('admin' if u['role']=='Admin' else ('dealer' if u['role']=='Dealer' else 'home')))
        flash('Login failed, or dealer account is awaiting approval.')
    body='''<div class="panel form"><h1>Welcome back</h1><form method="post"><label>Email</label><input class="field" type="email" name="email" required placeholder="you@example.com"><label>Password</label><input class="field" type="password" name="password" required><button class="btn">Login</button></form><hr><b>Demo accounts</b><p class="small">Customer: customer@demo.com / demo123<br>Dealer: dealer@demo.com / demo123<br>Admin: admin@demo.com / admin123</p><a href="{{url_for('register')}}">Register as a dealer</a></div>'''
    return page('Login',body)
@app.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        try:
            db().execute("INSERT INTO users(name,email,password,role,status,phone) VALUES(?,?,?,'Dealer','pending',?)",(request.form['name'],request.form['email'],generate_password_hash(request.form['password']),request.form['phone'])); db().commit(); flash('Dealer application submitted. Admin approval is required before login.'); return redirect(url_for('login'))
        except sqlite3.IntegrityError: flash('Email already registered.')
    return page('Dealer registration','''<div class="panel form"><h1>Dealer registration</h1><form method="post"><input class="field" name="name" required placeholder="Business / contact name"><input class="field" type="email" name="email" required placeholder="Email"><input class="field" name="phone" required placeholder="Phone"><input class="field" type="password" name="password" required placeholder="Password"><button class="btn">Submit for approval</button></form></div>''')
@app.route('/logout')
def logout(): session.clear(); return redirect(url_for('home'))

@app.route('/dealer')
@role_required('Dealer')
def dealer():
    u=current_user(); rows=db().execute('SELECT * FROM orders WHERE user_id=? ORDER BY created DESC',(u['id'],)).fetchall()
    return page('Dealer dashboard','''<h1>Dealer dashboard</h1><div class="panel"><h3>Wholesale account active</h3><p>Browse the catalog for discounted wholesale pricing. Add multiple units to your cart for bulk orders.</p><a class="btn" href="{{url_for('catalog')}}">Shop wholesale catalog</a></div><h2>Bulk order history</h2><table class="table"><tr><th>Order</th><th>Date</th><th>Total</th><th>Status</th></tr>{% for o in rows %}<tr><td>{{o.id}}</td><td>{{o.created}}</td><td>₹{{'%.0f'|format(o.total)}}</td><td>{{o.status}}</td></tr>{% endfor %}</table>''',rows=rows)

@app.route('/admin')
@role_required('Admin')
def admin():
    orders=db().execute('SELECT * FROM orders ORDER BY created DESC').fetchall(); dealers=db().execute("SELECT * FROM users WHERE role='Dealer' ORDER BY id DESC").fetchall(); services=db().execute('SELECT s.*,u.name AS customer FROM services s JOIN users u ON u.id=s.user_id ORDER BY s.id DESC').fetchall(); pending=sum(1 for d in dealers if d['status']=='pending');
    body='''<h1>Admin dashboard</h1><div class="grid"><div class="panel"><div class="muted">Orders</div><div class="stat">{{orders|length}}</div></div><div class="panel"><div class="muted">Dealer applications</div><div class="stat">{{pending}}</div></div><div class="panel"><div class="muted">Service requests</div><div class="stat">{{services|length}}</div></div></div><h2>Orders</h2><table class="table"><tr><th>Order ID</th><th>Customer</th><th>Amount</th><th>Payment</th><th>Status / action</th></tr>{% for o in orders %}<tr><td>{{o.id}}</td><td>{{o.customer}}</td><td>₹{{'%.0f'|format(o.total)}}</td><td>{{o.payment}}</td><td>{{o.status}} <form class="actions" method="post" action="{{url_for('order_status',oid=o.id)}}"><select name="status"><option>Confirmed</option><option>Processing</option><option>Shipped</option><option>Delivered</option><option>Cancelled</option></select><button class="btn">Update</button></form></td></tr>{% endfor %}</table><h2>Dealer approvals</h2><table class="table"><tr><th>Name</th><th>Email</th><th>Status</th><th>Action</th></tr>{% for d in dealers %}<tr><td>{{d.name}}</td><td>{{d.email}}</td><td>{{d.status}}</td><td>{% if d.status=='pending' %}<form method="post" action="{{url_for('extended.dealer_decision',uid=d.id,decision='approved')}}"><button class="btn">Approve</button></form> <form method="post" action="{{url_for('extended.dealer_decision',uid=d.id,decision='rejected')}}"><button class="btn red">Reject</button></form>{% endif %}</td></tr>{% endfor %}</table><h2>Service desk</h2><table class="table"><tr><th>Customer</th><th>Service</th><th>Slot</th><th>Address</th><th>Status</th></tr>{% for s in services %}<tr><td>{{s.customer}}</td><td>{{s.service}}</td><td>{{s.slot}}</td><td>{{s.address}}</td><td>{{s.status}} <form method="post" action="{{url_for('extended.service_update',sid=s.id)}}"><select name="status"><option>New</option><option>Assigned</option><option>In Progress</option><option>Completed</option><option>Cancelled</option></select><button class="btn">Update</button></form></td></tr>{% endfor %}</table><div class="panel"><h2>Daily AI social post</h2><p>Generate a sample product image and caption now, or enable the optional Meta Graph API integration using environment variables.</p><form method="post" action="{{url_for('run_automation')}}"><button class="btn">Generate today's post</button></form><a class="btn alt" href="{{url_for('automation_log')}}">View automation log</a></div>'''
    return page('Admin',body,orders=orders,dealers=dealers,services=services,pending=pending)
@app.route('/admin/dealer/<int:uid>',methods=['POST'])
@role_required('Admin')
def dealer_status(uid):
    db().execute("UPDATE users SET status='approved' WHERE id=? AND role='Dealer'",(uid,)); db().commit(); notify(uid,'Your dealer account has been approved. Wholesale pricing is now available.'); flash('Dealer approved.'); return redirect(url_for('admin'))
@app.route('/admin/order/<oid>',methods=['POST'])
@role_required('Admin')
def order_status(oid):
    status=request.form['status']; row=db().execute('SELECT user_id FROM orders WHERE id=?',(oid,)).fetchone(); db().execute('UPDATE orders SET status=? WHERE id=?',(status,oid)); db().commit();
    if row: notify(row['user_id'],f'Order {oid} status updated to {status}.')
    flash('Order status updated.'); return redirect(url_for('admin'))

@app.route('/automation/run',methods=['POST'])
@role_required('Admin')
def run_automation():
    p=db().execute('SELECT * FROM products ORDER BY RANDOM() LIMIT 1').fetchone(); caption=f"Meet the {p['name']} from Califnco WaterCare! Reliable quality for cleaner, healthier water. 💧\n\n#Califnco #WaterPurifier #CleanWater #WaterCare #HealthyHome #ROWater"
    os.makedirs(os.path.join(BASE,'static'),exist_ok=True); img=os.path.join(BASE,'static',f'daily_product_{date.today().isoformat()}.svg')
    # Create a shareable social graphic locally; no paid image API required for the demo.
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080"><defs><linearGradient id="b" x2="1" y2="1"><stop stop-color="#0e385e"/><stop offset="1" stop-color="#1198a0"/></linearGradient></defs><rect width="1080" height="1080" fill="url(#b)"/><circle cx="540" cy="420" r="260" fill="#ffffff" opacity=".12"/><text x="540" y="470" text-anchor="middle" font-size="260">💧</text><text x="540" y="760" text-anchor="middle" font-family="Arial" font-size="55" fill="white" font-weight="bold">{p['name'][:30]}</text><text x="540" y="850" text-anchor="middle" font-family="Arial" font-size="34" fill="#d8ffff">Pure water. Better living.</text><text x="540" y="970" text-anchor="middle" font-family="Arial" font-size="28" fill="white">CALIFNCO WATERCARE</text></svg>'''
    open(img,'w',encoding='utf8').write(svg)
    status='Generated locally (not published)'
    # Optional Instagram publishing requires a public image URL, IG business account and Meta token.
    token=os.getenv('META_ACCESS_TOKEN'); ig=os.getenv('INSTAGRAM_ACCOUNT_ID'); public_url=os.getenv('PUBLIC_IMAGE_BASE_URL')
    if token and ig and public_url:
        try:
            import requests
            image_url=public_url.rstrip('/')+'/'+os.path.basename(img)
            r=requests.post(f'https://graph.facebook.com/v20.0/{ig}/media',data={'image_url':image_url,'caption':caption,'access_token':token},timeout=25); r.raise_for_status(); creation=r.json()['id']
            r=requests.post(f'https://graph.facebook.com/v20.0/{ig}/media_publish',data={'creation_id':creation,'access_token':token},timeout=25); r.raise_for_status(); status='Published to Instagram'
        except Exception as e: status='Publish failed: '+str(e)[:160]
    db().execute('INSERT INTO automation(product_id,caption,image_path,status,created) VALUES(?,?,?,?,?)',(p['id'],caption,os.path.relpath(img,BASE),status,datetime.now().strftime('%d %b %Y %H:%M'))); db().commit(); flash('Daily post created: '+status); return redirect(url_for('automation_log'))
@app.route('/automation')
@role_required('Admin')
def automation_log():
    rows=db().execute('SELECT a.*,p.name FROM automation a JOIN products p ON p.id=a.product_id ORDER BY a.id DESC').fetchall()
    body='''<h1>Automation history</h1>{% for a in rows %}<div class="panel"><b>{{a.name}}</b><p>{{a.caption}}</p><p class="small muted">{{a.created}} · {{a.status}}</p><a class="btn alt" href="/{{a.image_path}}" target="_blank">Open generated image</a></div>{% else %}<p>No posts generated yet.</p>{% endfor %}<a class="btn" href="{{url_for('admin')}}">Back to admin</a>'''
    return page('Automation',body,rows=rows)

@app.route('/notifications')
@login_required
def notifications():
    rows=db().execute('SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC',(current_user()['id'],)).fetchall()
    return page('Notifications','''<h1>Notifications</h1>{% for n in rows %}<div class="panel">{{n.message}}<p class="small muted">{{n.created}}</p></div>{% else %}<p>No notifications.</p>{% endfor %}''',rows=rows)

def sync_order_integrations(order_id, user_row, total, items, address):
    """Best-effort optional Firestore, email, SMS and FCM delivery."""
    try:
        cred=os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
        if cred and os.path.exists(cred):
            import firebase_admin
            from firebase_admin import credentials, firestore, messaging
            if not firebase_admin._apps: firebase_admin.initialize_app(credentials.Certificate(cred))
            firestore.client().collection('orders').document(order_id).set({'orderId':order_id,'userId':user_row['id'],'customer':user_row['name'],'total':total,'items':items,'address':address,'status':'Confirmed','createdAt':datetime.utcnow()})
            db().execute('CREATE TABLE IF NOT EXISTS device_tokens(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,token TEXT UNIQUE)')
            tokens=db().execute('SELECT token FROM device_tokens WHERE user_id=?',(user_row['id'],)).fetchall()
            for token in tokens:
                try: messaging.send(messaging.Message(notification=messaging.Notification(title='Order placed',body=f'Order {order_id} confirmed'),token=token['token']))
                except Exception: pass
    except Exception as e: print('Firebase sync skipped:',e)
    try:
        if os.getenv('SMTP_HOST') and os.getenv('SMTP_USER') and os.getenv('SMTP_PASSWORD') and os.getenv('SMTP_FROM'):
            from email.message import EmailMessage
            import smtplib
            msg=EmailMessage();msg['Subject']=f'Califnco order {order_id}';msg['From']=os.getenv('SMTP_FROM');msg['To']=user_row['email'];msg.set_content(f'Thank you {user_row["name"]}. Your order {order_id} is confirmed. Total: INR {total:.2f}.')
            with smtplib.SMTP(os.getenv('SMTP_HOST'),int(os.getenv('SMTP_PORT','587')),timeout=15) as mail: mail.starttls();mail.login(os.getenv('SMTP_USER'),os.getenv('SMTP_PASSWORD'));mail.send_message(msg)
    except Exception as e: print('Email notification skipped:',e)
    try:
        if os.getenv('TEXTBEE_API_KEY') and os.getenv('TEXTBEE_DEVICE_ID') and user_row['phone']:
            import requests
            requests.post(f"https://api.textbee.dev/api/v1/gateway/devices/{os.getenv('TEXTBEE_DEVICE_ID')}/send-sms",headers={'x-api-key':os.getenv('TEXTBEE_API_KEY')},json={'recipients':[user_row['phone']],'message':f'Califnco: order {order_id} confirmed. Total INR {total:.0f}.'},timeout=15).raise_for_status()
    except Exception as e: print('SMS notification skipped:',e)

@app.route('/health')
def health(): return jsonify({'app':'Califnco WaterCare','status':'ok','products':db().execute('SELECT COUNT(*) FROM products').fetchone()[0]})

from extended import bp as extended_bp, start_scheduler
from integrations import bp as integrations_bp
app.register_blueprint(extended_bp)
app.register_blueprint(integrations_bp)

if __name__=='__main__':
    init_db()
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug: start_scheduler()
    print('\nCalifnco WaterCare is ready: http://127.0.0.1:5000')
    print('Demo logins: customer@demo.com / demo123 | dealer@demo.com / demo123 | admin@demo.com / admin123\n')
    app.run(debug=True,host='127.0.0.1',port=int(os.getenv('PORT','5000')),use_reloader=False)
