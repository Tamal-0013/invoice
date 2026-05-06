from flask import Flask, render_template, request, jsonify, send_file
import qrcode
import os
import json
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A6
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
import uuid

app = Flask(__name__)

# Shop Information
shop_details = {
    "name": "TAJ GENERAL STORE",
    "address": "123 Main Bazaar, City Center",
    "phone": "+92 123 4567890",
    "gst": "GST123456"
}

# Get the directory where this script is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_next_order_number():
    """Get and increment order number"""
    order_file = os.path.join(BASE_DIR, "last_order_number.txt")
    
    if os.path.exists(order_file):
        with open(order_file, 'r') as f:
            last_order = int(f.read().strip())
        order_number = last_order + 1
    else:
        order_number = 1
    
    with open(order_file, 'w') as f:
        f.write(str(order_number))
    
    return order_number

@app.route('/')
def index():
    """Serve the web form"""
    return render_template('index.html')

@app.route('/generate_invoice', methods=['POST'])
def generate_invoice():
    """Handle form submission and generate invoice"""
    try:
        # Get data from web form
        customer_name = request.form['customer_name']
        customer_email = request.form['customer_email']
        customer_phone = request.form.get('customer_phone', 'N/A')
        
        # Get items from form
        items = []
        item_names = request.form.getlist('item_name[]')
        item_prices = request.form.getlist('item_price[]')
        item_qtys = request.form.getlist('item_qty[]')
        
        for i in range(len(item_names)):
            if item_names[i] and item_prices[i]:
                qty = int(item_qtys[i]) if item_qtys[i] else 1
                price = float(item_prices[i])
                items.append({
                    "name": item_names[i],
                    "price": price,
                    "quantity": qty,
                    "total": price * qty
                })
        
        # Calculate totals
        subtotal = sum(item['total'] for item in items)
        tax_amount = subtotal * 0.10
        total_amount = subtotal + tax_amount
        
        # Get order number
        order_number = get_next_order_number()
        
        # Create order data
        order_data = {
            "order_number": order_number,
            "shop": shop_details,
            "customer": {
                "name": customer_name,
                "email": customer_email,
                "phone": customer_phone
            },
            "date": datetime.now().strftime("%Y-%m-%d"),
            "time": datetime.now().strftime("%I:%M:%S %p"),
            "items": items,
            "subtotal": round(subtotal, 2),
            "tax_percent": 10,
            "tax_amount": round(tax_amount, 2),
            "total": round(total_amount, 2)
        }
        
        # Generate QR code
        qr_json_data = json.dumps(order_data, indent=2)
        qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, 
                          box_size=10, border=4)
        qr.add_data(qr_json_data)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white")
        
        qr_temp_path = os.path.join(BASE_DIR, f"temp_qr_{order_number}.png")
        qr_img.save(qr_temp_path)
        
        # Create necessary directories
        invoices_dir = os.path.join(BASE_DIR, "invoices")
        os.makedirs(invoices_dir, exist_ok=True)
        
        # Generate simple PDF (avoiding complex styles for PythonAnywhere)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = os.path.join(invoices_dir, f"invoice_{order_number}_{timestamp}.pdf")
        
        # Create a simple PDF
        from reportlab.lib.pagesizes import A5
        doc = SimpleDocTemplate(pdf_filename, pagesize=A5)
        story = []
        
        styles = getSampleStyleSheet()
        story.append(Paragraph(f"<b>{shop_details['name']}</b>", styles['Title']))
        story.append(Paragraph(shop_details['address'], styles['Normal']))
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"<b>ORDER #{order_number}</b>", styles['Heading2']))
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"Customer: {customer_name}", styles['Normal']))
        story.append(Paragraph(f"Email: {customer_email}", styles['Normal']))
        story.append(Paragraph(f"Date: {order_data['date']}", styles['Normal']))
        story.append(Spacer(1, 10))
        
        # Add items
        story.append(Paragraph("<b>Items:</b>", styles['Normal']))
        for item in items:
            story.append(Paragraph(f"- {item['name']} x{item['quantity']}: ${item['total']:.2f}", styles['Normal']))
        
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"Subtotal: ${subtotal:.2f}", styles['Normal']))
        story.append(Paragraph(f"Tax (10%): ${tax_amount:.2f}", styles['Normal']))
        story.append(Paragraph(f"<b>TOTAL: ${total_amount:.2f}</b>", styles['Heading4']))
        story.append(Spacer(1, 10))
        
        # Add QR code
        qr_for_pdf = Image(qr_temp_path, width=50, height=50)
        story.append(qr_for_pdf)
        
        doc.build(story)
        
        # Save QR code permanently
        qr_dir = os.path.join(BASE_DIR, "qr_codes")
        os.makedirs(qr_dir, exist_ok=True)
        qr_filename = os.path.join(qr_dir, f"qr_order_{order_number}_{timestamp}.png")
        qr_img.save(qr_filename)
        
        # Save JSON data
        data_dir = os.path.join(BASE_DIR, "data")
        os.makedirs(data_dir, exist_ok=True)
        json_filename = os.path.join(data_dir, f"order_{order_number}_{timestamp}.json")
        with open(json_filename, 'w', encoding='utf-8') as f:
            json.dump(order_data, f, indent=4)
        
        # Clean up temp file
        if os.path.exists(qr_temp_path):
            os.remove(qr_temp_path)
        
        return jsonify({
            'success': True,
            'order_number': order_number,
            'pdf_filename': os.path.relpath(pdf_filename, BASE_DIR),
            'total': f"${total_amount:.2f}",
            'customer_email': customer_email
        })
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/download/<path:filename>')
def download(filename):
    """Download the generated PDF"""
    file_path = os.path.join(BASE_DIR, filename)
    return send_file(file_path, as_attachment=True)

if __name__ == '__main__':
    app.run()