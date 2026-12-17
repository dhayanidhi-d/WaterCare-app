"""Optional integrations for Califnco WaterCare. All external services require owner credentials."""
import os, hmac, hashlib, secrets, json
from datetime import datetime, date
from flask import Blueprint, request, jsonify, current_app, session

bp = Blueprint('integrations', __name__)

def _db():
    from app import db
    return db()

def _user():
    from app import current_user
    return current_user()

def _admin():
    u=_user()
    return bool(u and u['role']=='Admin')

def _log(channel,status,detail):
    try:
        _db().execute('CREATE TABLE IF NOT EXISTS integration_logs(id INTEGER PRIMARY KEY AUTOINCREMENT,channel TEXT,status TEXT,detail TEXT,created TEXT)')
        _db().execute('INSERT INTO integration_logs(channel,status,detail,created) VALUES(?,?,?,?)',(channel,status,str(detail)[:400],datetime.now().isoformat()))
        _db().commit()
    except Exception: pass

@bp.get('/api/integrations/status')
def status():
    if not _admin(): return jsonify(error='Admin login required'),403
    return jsonify({
      'firebase':bool(os.getenv('FIREBASE_PROJECT_ID') and os.getenv('FIREBASE_API_KEY')),
      'razorpay_test':bool(os.getenv('RAZORPAY_KEY_ID') and os.getenv('RAZORPAY_KEY_SECRET')),
      'email':bool(os.getenv('SMTP_HOST') and os.getenv('SMTP_USER')),
      'sms':bool(os.getenv('TEXTBEE_API_KEY') and os.getenv('TEXTBEE_DEVICE_ID')),
      'instagram':bool(os.getenv('META_ACCESS_TOKEN') and os.getenv('INSTAGRAM_ACCOUNT_ID') and os.getenv('PUBLIC_IMAGE_BASE_URL')),
      'ai_caption':bool(os.getenv('GROQ_API_KEY')),'ai_image':bool(os.getenv('HF_TOKEN')),
      'waha':bool(os.getenv('WAHA_URL') and os.getenv('WAHA_API_KEY'))})

@bp.post('/api/razorpay/order')
def razorpay_order():
    if not _user(): return jsonify(error='Login required'),401
    if not os.getenv('RAZORPAY_KEY_ID') or not os.getenv('RAZORPAY_KEY_SECRET'): return jsonify(error='Configure Razorpay test keys in .env'),503
    data=request.get_json(silent=True) or {}
    try:
        amount=int(round(float(data.get('amount',0))*100))
        if amount<=0 or amount>50000000: raise ValueError('Invalid amount')
        import requests
        r=requests.post('https://api.razorpay.com/v1/orders',auth=(os.environ['RAZORPAY_KEY_ID'],os.environ['RAZORPAY_KEY_SECRET']),json={'amount':amount,'currency':'INR','receipt':'cf_'+secrets.token_hex(6)},timeout=20)
        r.raise_for_status(); order=r.json()
        _db().execute('CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY AUTOINCREMENT,provider_order_id TEXT,payment_id TEXT,status TEXT,created TEXT)')
        _db().execute('INSERT INTO payments(provider_order_id,status,created) VALUES(?,?,?)',(order['id'],'created',datetime.now().isoformat())); _db().commit()
        return jsonify(key_id=os.environ['RAZORPAY_KEY_ID'],order_id=order['id'],amount=amount,currency='INR')
    except Exception as e: return jsonify(error=str(e)),400

@bp.post('/api/razorpay/verify')
def razorpay_verify():
    if not _user(): return jsonify(error='Login required'),401
    d=request.get_json(silent=True) or {}; secret=os.getenv('RAZORPAY_KEY_SECRET','')
    expected=hmac.new(secret.encode(),f"{d.get('razorpay_order_id','')}|{d.get('razorpay_payment_id','')}".encode(),hashlib.sha256).hexdigest() if secret else ''
    if not expected or not hmac.compare_digest(expected,d.get('razorpay_signature','')): return jsonify(ok=False,error='Signature verification failed'),400
    _db().execute('UPDATE payments SET payment_id=?,status=? WHERE provider_order_id=?',(d['razorpay_payment_id'],'paid',d['razorpay_order_id'])); _db().commit()
    return jsonify(ok=True)

@bp.post('/api/register-device')
def register_device():
    if not _user(): return jsonify(error='Login required'),401
    token=(request.get_json(silent=True) or {}).get('token','').strip()
    if not token:return jsonify(error='FCM token required'),400
    _db().execute('CREATE TABLE IF NOT EXISTS device_tokens(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,token TEXT UNIQUE)')
    _db().execute('INSERT OR IGNORE INTO device_tokens(user_id,token) VALUES(?,?)',(_user()['id'],token));_db().commit()
    return jsonify(ok=True)

@bp.post('/api/notify/test')
def notify_test():
    if not _admin(): return jsonify(error='Admin login required'),403
    d=request.get_json(silent=True) or {}; channel=d.get('channel'); message=d.get('message','Califnco WaterCare test notification')
    try:
        if channel=='email':
            from email.message import EmailMessage
            import smtplib
            msg=EmailMessage();msg['Subject']='Califnco WaterCare test';msg['From']=os.environ['SMTP_FROM'];msg['To']=d['to'];msg.set_content(message)
            with smtplib.SMTP(os.environ['SMTP_HOST'],int(os.getenv('SMTP_PORT','587')),timeout=15) as s:s.starttls();s.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']);s.send_message(msg)
        elif channel=='sms':
            import requests
            r=requests.post(f"https://api.textbee.dev/api/v1/gateway/devices/{os.environ['TEXTBEE_DEVICE_ID']}/send-sms",headers={'x-api-key':os.environ['TEXTBEE_API_KEY']},json={'recipients':[d['to']],'message':message},timeout=20);r.raise_for_status()
        else:return jsonify(error='Use email or sms'),400
        _log(channel,'sent',d.get('to'));return jsonify(ok=True)
    except Exception as e:_log(channel,'error',e);return jsonify(error=str(e)),400

@bp.post('/api/automation/run')
def automation_run():
    if not _admin(): return jsonify(error='Admin login required'),403
    try:
        from app import scheduled_social_post
        scheduled_social_post();return jsonify(ok=True,message='Automation job executed. Check /automation history.')
    except Exception as e:return jsonify(ok=False,error=str(e)),500

@bp.post('/api/waha/status')
def waha_status():
    if not _admin(): return jsonify(error='Admin login required'),403
    if not os.getenv('WAHA_URL') or not os.getenv('WAHA_API_KEY'):return jsonify(error='Configure WAHA_URL and WAHA_API_KEY'),503
    try:
        import requests
        r=requests.get(os.getenv('WAHA_URL').rstrip('/')+'/api/sessions',headers={'X-Api-Key':os.getenv('WAHA_API_KEY')},timeout=15);r.raise_for_status();return jsonify(sessions=r.json())
    except Exception as e:return jsonify(error=str(e)),502
