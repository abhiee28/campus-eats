from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
import sqlite3, os, io, secrets, socket
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-this-secret-key')
DB = os.path.join(os.path.dirname(__file__), 'campus_eats.db')
ADMIN_USER = 'admin'
ADMIN_PASS = os.environ.get('ADMIN_PASSWORD', 'CampusEats!2026')

MENU = [
 ('Burger Rebel','Food','Burger juicy dengan saus rebel.', '🍔',22000,25),
 ('Chicken Rice','Food','Ayam crispy, nasi dan saus pilihan.', '🍗',18000,30),
 ('Indomie Riot','Food','Indomie pedas dengan topping telur.', '🍜',15000,30),
 ('French Fries','Snack','Kentang goreng renyah.', '🍟',12000,25),
 ('Ice Coffee Culture','Drink','Kopi susu dingin.', '🧋',16000,30),
 ('Lemon Tea','Drink','Teh lemon segar.', '🍋',10000,30),
]

def db():
    con=sqlite3.connect(DB); con.row_factory=sqlite3.Row; return con

def init_db():
    con=db(); c=con.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,category TEXT,description TEXT,emoji TEXT,price INTEGER,stock INTEGER,active INTEGER DEFAULT 1)''')
    c.execute('''CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT,customer TEXT,phone TEXT,table_no TEXT,items TEXT,total INTEGER,payment TEXT,payment_status TEXT DEFAULT 'Pending',status TEXT DEFAULT 'Pending',created TEXT,proof TEXT DEFAULT '',points_awarded INTEGER DEFAULT 0)''')
    c.execute('''CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY AUTOINCREMENT,customer TEXT,order_id INTEGER,rating INTEGER,comment TEXT,created TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS vouchers(code TEXT PRIMARY KEY,discount INTEGER,active INTEGER DEFAULT 1)''')
    if c.execute('SELECT COUNT(*) FROM products').fetchone()[0]==0:
        c.executemany('INSERT INTO products(name,category,description,emoji,price,stock,active) VALUES(?,?,?,?,?,?,1)',MENU)
    if c.execute('SELECT COUNT(*) FROM vouchers').fetchone()[0]==0:
        c.executemany('INSERT INTO vouchers(code,discount,active) VALUES(?,?,1)', [('REBEL10',10),('HEMAT5',5)])
    con.commit(); con.close()
init_db()

def cart(): return session.setdefault('cart', {})
def admin(): return session.get('admin') is True

@app.route('/')
def home():
    con=db(); products=con.execute('SELECT * FROM products WHERE active=1 ORDER BY category,name').fetchall(); con.close()
    table=request.args.get('table','')
    return render_template('home.html',products=products,table=table,cart=cart())

@app.route('/add/<int:pid>',methods=['POST'])
def add(pid):
    con=db(); p=con.execute('SELECT * FROM products WHERE id=? AND active=1',(pid,)).fetchone(); con.close()
    if not p: flash('Menu tidak ditemukan.'); return redirect(url_for('home'))
    c=cart(); c[str(pid)]=int(c.get(str(pid),0))+1; session['cart']=c
    flash(p['name']+' ditambahkan ke keranjang.'); return redirect(url_for('home',table=request.form.get('table','')))

@app.route('/cart')
def cart_page():
    con=db(); items=[]; total=0
    for pid,qty in cart().items():
        p=con.execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone()
        if p and p['active']:
            qty=min(int(qty),p['stock']); items.append({'p':p,'qty':qty,'subtotal':qty*p['price']}); total+=qty*p['price']
    con.close(); return render_template('cart.html',items=items,total=total,table=request.args.get('table',''))

@app.route('/checkout',methods=['POST'])
def checkout():
    customer=request.form.get('customer','').strip(); phone=request.form.get('phone','').strip(); table_no=request.form.get('table','').strip(); payment=request.form.get('payment','').strip()
    if not customer or not phone or payment not in ('QRIS','Transfer bank','Bayar di kasir'):
        flash('Lengkapi nama, nomor HP, dan metode pembayaran.'); return redirect(url_for('cart_page',table=table_no))
    con=db(); lines=[]; total=0
    for pid,qty in cart().items():
        p=con.execute('SELECT * FROM products WHERE id=? AND active=1',(pid,)).fetchone()
        if p and p['stock']>0:
            qty=min(int(qty),p['stock']); lines.append(f"{p['emoji']} {p['name']} x{qty}"); total+=qty*p['price']
    if not lines: con.close(); flash('Keranjang kosong.'); return redirect(url_for('home'))
    voucher=request.form.get('voucher','').strip().upper()
    v=con.execute('SELECT discount FROM vouchers WHERE code=? AND active=1',(voucher,)).fetchone() if voucher else None
    if v: total=max(0,total-(total*v['discount']//100))
    cur=con.cursor(); cur.execute('INSERT INTO orders(customer,phone,table_no,items,total,payment,payment_status,status,created) VALUES(?,?,?,?,?,?,?, ?,?)',(customer,phone,table_no,', '.join(lines),total,payment,'Pending','Pending',datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    oid=cur.lastrowid
    for pid,qty in cart().items():
        p=con.execute('SELECT stock FROM products WHERE id=?',(pid,)).fetchone()
        if p: con.execute('UPDATE products SET stock=MAX(0,stock-?) WHERE id=?',(min(int(qty),p['stock']),pid))
    con.commit(); con.close(); session['cart']={}
    return render_template('confirmation.html',oid=oid,payment=payment,total=total)

@app.route('/order/<int:oid>')
def track(oid):
    con=db(); o=con.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone(); con.close()
    if not o: return 'Pesanan tidak ditemukan',404
    return render_template('track.html',o=o)

@app.route('/admin/login',methods=['GET','POST'])
def admin_login():
    if request.method=='POST':
        if request.form.get('username')==ADMIN_USER and secrets.compare_digest(request.form.get('password',''),ADMIN_PASS): session['admin']=True; return redirect(url_for('dashboard'))
        flash('Username atau password salah.')
    return render_template('login.html')

@app.route('/admin/logout')
def admin_logout(): session.pop('admin',None); return redirect(url_for('admin_login'))

@app.route('/admin')
@app.route('/admin/dashboard')
def dashboard():
    if not admin(): return redirect(url_for('admin_login'))
    con=db(); orders=con.execute('SELECT * FROM orders ORDER BY id DESC').fetchall(); products=con.execute('SELECT * FROM products ORDER BY id').fetchall(); total=con.execute("SELECT COALESCE(SUM(total),0) FROM orders WHERE status='Completed'").fetchone()[0]; pending=con.execute("SELECT COUNT(*) FROM orders WHERE status!='Completed'").fetchone()[0]; con.close()
    return render_template('admin.html',orders=orders,products=products,total=total,pending=pending)

@app.route('/admin/orders/new')
def new_orders():
    if not admin(): return jsonify({'error':'unauthorized'}),401
    con=db(); rows=con.execute("SELECT id,customer,table_no,total,created FROM orders WHERE id>? ORDER BY id DESC",(int(request.args.get('after',0)),)).fetchall(); con.close()
    return jsonify([dict(r) for r in rows])

@app.route('/admin/order/<int:oid>/<action>',methods=['POST'])
def order_action(oid,action):
    if not admin(): return redirect(url_for('admin_login'))
    allowed={'paid':'payment_status','processing':'status','preparing':'status','completed':'status','reject':'status'}
    if action not in allowed: flash('Aksi tidak dikenal.'); return redirect(url_for('dashboard'))
    con=db(); o=con.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone()
    if not o: con.close(); flash('Pesanan tidak ditemukan.'); return redirect(url_for('dashboard'))
    if action=='paid':
        con.execute("UPDATE orders SET payment_status='Paid' WHERE id=?",(oid,))
        if o['payment']=='Bayar di kasir': con.execute("UPDATE orders SET payment_status='Paid' WHERE id=?",(oid,))
    elif action=='reject': con.execute("UPDATE orders SET status='Rejected',payment_status='Rejected' WHERE id=?",(oid,))
    else:
        new={'processing':'Processing','preparing':'Preparing','completed':'Completed'}[action]
        if action=='completed' and o['payment_status']!='Paid': flash('Konfirmasi pembayaran terlebih dahulu.'); con.close(); return redirect(url_for('dashboard'))
        con.execute('UPDATE orders SET status=? WHERE id=?',(new,oid))
        if action=='completed' and not o['points_awarded']:
            con.execute('UPDATE orders SET points_awarded=1 WHERE id=?',(oid,))
    con.commit(); con.close(); flash('Pesanan diperbarui.'); return redirect(url_for('dashboard'))

@app.route('/admin/product/<int:pid>/stock',methods=['POST'])
def stock(pid):
    if not admin(): return redirect(url_for('admin_login'))
    try: n=max(0,int(request.form.get('stock',0)))
    except: n=0
    con=db(); con.execute('UPDATE products SET stock=? WHERE id=?',(n,pid)); con.commit(); con.close(); flash('Stok diperbarui.'); return redirect(url_for('dashboard'))

@app.route('/admin/vouchers',methods=['POST'])
def voucher_add():
    if not admin(): return redirect(url_for('admin_login'))
    code=request.form.get('code','').strip().upper(); discount=max(1,min(90,int(request.form.get('discount',5))))
    con=db(); con.execute('INSERT OR REPLACE INTO vouchers(code,discount,active) VALUES(?,?,1)',(code,discount)); con.commit(); con.close(); flash('Voucher tersimpan.'); return redirect(url_for('dashboard'))

@app.route('/table/<int:table_no>')
def table_menu(table_no): return redirect(url_for('home',table=table_no))

@app.route('/qr/<int:table_no>')
def qr(table_no):
    # Generate QR image directly, with explicit error handling and PNG output.
    if table_no < 1 or table_no > 20:
        return 'Nomor meja harus 1 sampai 20.', 404
    try:
        import qrcode
        from qrcode.constants import ERROR_CORRECT_M
        qr_obj = qrcode.QRCode(version=None, error_correction=ERROR_CORRECT_M,
                               box_size=10, border=4)
        public_base = os.environ.get('PUBLIC_BASE_URL', '').strip().rstrip('/')
        # PUBLIC_BASE_URL should be the deployed public HTTPS URL; otherwise use the current host.
        base_url = public_base if public_base else request.host_url.rstrip('/')
        target_url = base_url + f'/table/{table_no}'
        qr_obj.add_data(target_url)
        qr_obj.make(fit=True)
        img = qr_obj.make_image(fill_color='black', back_color='white')
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)
        return send_file(buf, mimetype='image/png', download_name=f'meja-{table_no}.png')
    except ImportError:
        return 'Library QR belum terpasang. Jalankan: python -m pip install qrcode[pil]', 500
    except Exception as exc:
        app.logger.exception('QR generation failed')
        return f'Gagal membuat QR: {exc}', 500

@app.route('/health')
def health(): return 'CAMPUS EATS is running.'

if __name__=='__main__':
    print('CAMPUS EATS starting. Admin username: admin')
    print('For cross-network QR use PUBLIC_BASE_URL set to your public deployment URL.')
    app.run(host='0.0.0.0',port=5000,debug=False)
