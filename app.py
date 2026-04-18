from flask import Flask, render_template, request, jsonify, send_file
import os
import sqlite3
import uuid
import qrcode
import io
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

app = Flask(__name__)
DB_NAME = "business_cards.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS employees (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        position TEXT,
        phone TEXT,
        email TEXT,
        company TEXT,
        website TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/cards', methods=['GET'])
def get_cards():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT id, name, position, phone, email, company, website, created_at FROM employees ORDER BY created_at DESC')
    cards = [dict(zip(['id', 'name', 'position', 'phone', 'email', 'company', 'website', 'created_at'], row)) for row in c.fetchall()]
    conn.close()
    return jsonify(cards)

@app.route('/api/cards', methods=['POST'])
def create_card():
    data = request.json
    card_id = str(uuid.uuid4())[:8]
    
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''INSERT INTO employees (id, name, position, phone, email, company, website)
                VALUES (?, ?, ?, ?, ?, ?, ?)''',
             (card_id, data.get('name'), data.get('position'), data.get('phone'), 
              data.get('email'), data.get('company'), data.get('website')))
    conn.commit()
    conn.close()
    
    return jsonify({'id': card_id, 'message': 'Card created'})

@app.route('/api/cards/<card_id>', methods=['GET'])
def get_card(card_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT id, name, position, phone, email, company, website FROM employees WHERE id = ?', (card_id,))
    row = c.fetchone()
    conn.close()
    
    if row:
        card = dict(zip(['id', 'name', 'position', 'phone', 'email', 'company', 'website'], row))
        return jsonify(card)
    return jsonify({'error': 'Card not found'}), 404

@app.route('/api/cards/<card_id>', methods=['DELETE'])
def delete_card(card_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('DELETE FROM employees WHERE id = ?', (card_id,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Card deleted'})

@app.route('/card/<card_id>')
def show_card(card_id):
    return render_template('card.html', card_id=card_id)

@app.route('/api/image/<card_id>')
def generate_image(card_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT name, position, phone, email, company, website FROM employees WHERE id = ?', (card_id,))
    row = c.fetchone()
    conn.close()
    
    if not row:
        return 'Not found', 404
    
    name, position, phone, email, company, website = row
    
    img = Image.new('RGB', (600, 400), 'white')
    draw = ImageDraw.Draw(img)
    
    try:
        font_small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
        font_medium = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 18)
        font_large = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 24)
    except:
        font_small = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_large = ImageFont.load_default()
    
    name_parts = name.split()
    initials = ''.join([p[0] for p in name_parts]).upper()[:2]
    
    draw.ellipse([260, 40, 340, 120], fill='black')
    draw.text((300, 80), initials, fill='white', font=font_large, anchor='mm')
    
    draw.text((300, 150), company or '', fill='gray', font=font_small, anchor='mm')
    draw.text((300, 180), name, fill='black', font=font_medium, anchor='mm')
    draw.text((300, 210), position or '', fill='gray', font=font_small, anchor='mm')
    
    y = 260
    if phone:
        draw.text((300, y), phone, fill='black', font=font_small, anchor='mm')
        y += 30
    if email:
        draw.text((300, y), email, fill='black', font=font_small, anchor='mm')
        y += 30
    if website:
        draw.text((300, y), website, fill='black', font=font_small, anchor='mm')
    
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    buf.seek(0)
    
    return send_file(buf, mimetype='image/png')

@app.route('/api/qr/<card_id>')
def generate_qr(card_id):
    qr_url = request.host_url + f'card/{card_id}'
    
    qr = qrcode.QRCode(box_size=10, border=2)
    qr.add_data(qr_url)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color='black', back_color='white')
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    buf.seek(0)
    
    return send_file(buf, mimetype='image/png')

@app.route('/api/vcard/<card_id>')
def generate_vcard(card_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('SELECT name, position, phone, email, company, website FROM employees WHERE id = ?', (card_id,))
    row = c.fetchone()
    conn.close()
    
    if not row:
        return jsonify({'error': 'Card not found'}), 404
    
    name, position, phone, email, company, website = row
    parts = name.split()
    last = parts[-1] if parts else ''
    first = ' '.join(parts[:-1]) if len(parts) > 1 else ''
    vcard = f'''BEGIN:VCARD
VERSION:3.0
N:{last};{first};;;
FN:{name}
ORG:{company}
TITLE:{position}
TEL;TYPE=CELL:{phone}
EMAIL:{email}
URL:{website}
END:VCARD'''
    
    buf = io.BytesIO(vcard.encode('utf-8'))
    return send_file(buf, mimetype='text/vcard', as_attachment=True, download_name=f'{name}.vcf')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    app.run(debug=False, port=port, host='0.0.0.0')