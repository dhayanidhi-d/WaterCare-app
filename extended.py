"""Additional profile, admin workflow and scheduled AI publishing features."""
import os, random, requests
from datetime import datetime, date
from functools import wraps
from flask import Blueprint, request, redirect, url_for, flash, render_template_string
bp=Blueprint('extended',__name__)
def db():
 from app import db as getdb
 return getdb()
def user():
 from app import current_user
 return current_user()
# Import app decorators only when a request is handled. Importing them while
# app.py is still importing this blueprint creates a circular-import failure.
def login_required(fn):
 @wraps(fn)
 def wrapper(*args, **kwargs):
  from app import login_required as app_login_required
  return app_login_required(fn)(*args, **kwargs)
 return wrapper

def role_required(role):
 def decorate(fn):
  @wraps(fn)
  def wrapper(*args, **kwargs):
   from app import role_required as app_role_required
   return app_role_required(role)(fn)(*args, **kwargs)
  return wrapper
 return decorate

@bp.route('/profile',methods=['GET','POST'])
@login_required
def profile():
 u=user()
 if request.method=='POST':
  db().execute('UPDATE users SET name=?,phone=? WHERE id=?',(request.form.get('name',u['name']),request.form.get('phone',u['phone']),u['id']))
  address=request.form.get('address','').strip()
  if address:
   db().execute('CREATE TABLE IF NOT EXISTS addresses(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,label TEXT,address TEXT,lat REAL,lon REAL,is_default INTEGER DEFAULT 0)')
   db().execute('UPDATE addresses SET is_default=0 WHERE user_id=?',(u['id'],))
   db().execute('INSERT INTO addresses(user_id,label,address,lat,lon,is_default) VALUES(?,?,?,?,?,1)',(u['id'],request.form.get('label','Home'),address,request.form.get('lat') or None,request.form.get('lon') or None))
  db().commit();flash('Profile saved.');return redirect(url_for('extended.profile'))
 db().execute('CREATE TABLE IF NOT EXISTS addresses(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,label TEXT,address TEXT,lat REAL,lon REAL,is_default INTEGER DEFAULT 0)')
 rows=db().execute('SELECT * FROM addresses WHERE user_id=? ORDER BY is_default DESC,id DESC',(u['id'],)).fetchall()
 from app import page
 body='''<h1>My profile</h1><form class="panel form" method="post"><label>Name</label><input class="field" name="name" value="{{u.name}}" required><label>Phone</label><input class="field" name="phone" value="{{u.phone}}"><h3>Delivery address</h3><input class="field" name="label" placeholder="Home / Office"><textarea class="field" id="address" name="address" placeholder="Click map or type address"></textarea><input type="hidden" name="lat" id="lat"><input type="hidden" name="lon" id="lon"><div id="map" style="height:260px;border-radius:12px"></div><button class="btn">Save profile</button></form><h2>Saved addresses</h2>{% for a in rows %}<div class="panel">{{a.label}} · {{a.address}} {% if a.is_default %}<span class="pill">Default</span>{% endif %}</div>{% else %}<p>No addresses saved.</p>{% endfor %}<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"><script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script>const map=L.map('map').setView([13.0475,80.2209],12);L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OpenStreetMap'}).addTo(map);let marker;map.on('click',async e=>{lat.value=e.latlng.lat;lon.value=e.latlng.lng;if(marker)marker.remove();marker=L.marker(e.latlng).addTo(map);try{let r=await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${e.latlng.lat}&lon=${e.latlng.lng}`);let j=await r.json();address.value=j.display_name||`${e.latlng.lat},${e.latlng.lng}`}catch(err){address.value=`${e.latlng.lat},${e.latlng.lng}`}})</script>'''
 return page('Profile',body,u=u,rows=rows)

@bp.route('/admin/dealer/<int:uid>/decision/<decision>',methods=['POST'])
@role_required('Admin')
def dealer_decision(uid,decision):
 if decision not in ('approved','rejected'):return 'Invalid decision',400
 db().execute("UPDATE users SET status=? WHERE id=? AND role='Dealer'",(decision,uid));db().commit()
 from app import notify
 notify(uid,'Your dealer application was '+decision+'.');flash('Dealer '+decision+'.');return redirect(url_for('admin'))

@bp.route('/admin/service/<int:sid>',methods=['POST'])
@role_required('Admin')
def service_update(sid):
 status=request.form.get('status','New')
 if status not in ('New','Assigned','In Progress','Completed','Cancelled'):return 'Invalid status',400
 row=db().execute('SELECT user_id FROM services WHERE id=?',(sid,)).fetchone();db().execute('UPDATE services SET status=? WHERE id=?',(status,sid));db().commit()
 if row:
  from app import notify
  notify(row['user_id'],'Service status: '+status)
 flash('Service updated.');return redirect(url_for('admin'))

def scheduled_social_post():
 """Daily product post. AI providers and Meta publishing activate only with credentials."""
 from app import app, db as getdb
 with app.app_context():
  p=getdb().execute('SELECT * FROM products ORDER BY RANDOM() LIMIT 1').fetchone()
  if not p:return
  caption=f"Meet {p['name']} from Califnco WaterCare. Reliable water care for your home and business. #Califnco #CleanWater #WaterPurifier #WaterCare #HealthyHome"
  if os.getenv('GROQ_API_KEY'):
   try:
    r=requests.post('https://api.groq.com/openai/v1/chat/completions',headers={'Authorization':'Bearer '+os.environ['GROQ_API_KEY']},json={'model':os.getenv('GROQ_MODEL','llama-3.1-8b-instant'),'messages':[{'role':'user','content':f'Write an accurate Instagram caption with hashtags for {p["name"]}. Do not invent technical specifications.'}]},timeout=30);r.raise_for_status();caption=r.json()['choices'][0]['message']['content']
   except Exception as e: print('Groq:',e)
  os.makedirs(os.path.join(os.path.dirname(__file__),'static'),exist_ok=True)
  image=os.path.join(os.path.dirname(__file__),'static',f'daily-{date.today().isoformat()}.png')
  generated=False
  if os.getenv('HF_TOKEN'):
   try:
    endpoint=os.getenv('HF_IMAGE_ENDPOINT','https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell')
    r=requests.post(endpoint,headers={'Authorization':'Bearer '+os.environ['HF_TOKEN'],'Accept':'image/png'},json={'inputs':f'Clean realistic ecommerce studio photograph of {p["name"]}, white and aqua background, no text, square'},timeout=120);r.raise_for_status();open(image,'wb').write(r.content);generated=True
   except Exception as e:print('Image generation:',e)
  if not generated:
   image=image[:-4]+'.svg';open(image,'w',encoding='utf8').write(f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1080"><rect width="100%" height="100%" fill="#e9f8f8"/><circle cx="540" cy="390" r="230" fill="#128899" opacity=".18"/><text x="540" y="450" text-anchor="middle" font-size="220">💧</text><text x="540" y="760" text-anchor="middle" font-size="48" fill="#123">{p["name"][:32]}</text><text x="540" y="850" text-anchor="middle" font-size="30" fill="#167">CALIFNCO WATERCARE</text></svg>')
  status='Generated locally; not published'
  if os.getenv('META_ACCESS_TOKEN') and os.getenv('INSTAGRAM_ACCOUNT_ID') and os.getenv('PUBLIC_IMAGE_BASE_URL') and generated:
   try:
    url=os.getenv('PUBLIC_IMAGE_BASE_URL').rstrip('/')+'/'+os.path.basename(image);version=os.getenv('META_GRAPH_VERSION','v22.0');base=f'https://graph.facebook.com/{version}/{os.environ["INSTAGRAM_ACCOUNT_ID"]}'
    r=requests.post(base+'/media',data={'image_url':url,'caption':caption,'access_token':os.environ['META_ACCESS_TOKEN']},timeout=30);r.raise_for_status();cid=r.json()['id']
    r=requests.post(base+'/media_publish',data={'creation_id':cid,'access_token':os.environ['META_ACCESS_TOKEN']},timeout=30);r.raise_for_status();status='Published to Instagram'
   except Exception as e:status='Instagram publish failed: '+str(e)[:150]
  getdb().execute('INSERT INTO automation(product_id,caption,image_path,status,created) VALUES(?,?,?,?,?)',(p['id'],caption,os.path.relpath(image,os.path.dirname(__file__)),status,datetime.now().isoformat()));getdb().commit()

def start_scheduler():
 if os.getenv('ENABLE_SCHEDULER','1')!='1' or os.getenv('VERCEL'):return
 try:
  from apscheduler.schedulers.background import BackgroundScheduler
  scheduler=BackgroundScheduler(timezone=os.getenv('APP_TIMEZONE','Asia/Kolkata'))
  scheduler.add_job(scheduled_social_post,'cron',hour=int(os.getenv('POST_HOUR','9')),minute=int(os.getenv('POST_MINUTE','0')),id='daily-product-post',replace_existing=True)
  scheduler.start()
  from app import app
  app.config['scheduler']=scheduler
 except Exception as e:print('Scheduler disabled:',e)
