from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
import json
import os
import io
import zipfile
import shutil
import traceback
from datetime import datetime
from werkzeug.utils import secure_filename

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    print("⚠️ Pillow не установлен. Фото не будут сжиматься. pip install Pillow")

# ============ НАСТРОЙКИ ============
app = Flask(__name__, static_folder='static')
CORS(app)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
UPLOADS_DIR = os.path.join(BASE_DIR, 'uploads')
STATIC_DIR = os.path.join(BASE_DIR, 'static')
PRODUCTS_FILE = os.path.join(DATA_DIR, 'products.json')
SOLD_FILE = os.path.join(DATA_DIR, 'sold.json')
DROM_CSV_FILE = os.path.join(STATIC_DIR, 'drom_export.csv')

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


# ============ РАБОТА С ФАЙЛАМИ ============
def load_products():
    if not os.path.exists(PRODUCTS_FILE):
        save_products([])
        return []
    try:
        with open(PRODUCTS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"⚠️ Ошибка загрузки products.json: {e}")
        return []


def save_products(data):
    try:
        temp = PRODUCTS_FILE + '.tmp'
        with open(temp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(PRODUCTS_FILE):
            os.remove(PRODUCTS_FILE)
        os.rename(temp, PRODUCTS_FILE)
        return True
    except Exception as e:
        print(f"❌ Ошибка сохранения: {e}")
        return False


def load_sold():
    if not os.path.exists(SOLD_FILE):
        return []
    try:
        with open(SOLD_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return []


def save_sold(data):
    try:
        temp = SOLD_FILE + '.tmp'
        with open(temp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(SOLD_FILE):
            os.remove(SOLD_FILE)
        os.rename(temp, SOLD_FILE)
    except Exception as e:
        print(f"❌ Ошибка сохранения sold: {e}")


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ============ ГЕНЕРАЦИЯ CSV ============
def generate_drom_csv():
    try:
        products = load_products()
        output = io.StringIO()
        output.write('\ufeff')

        headers = [
            'Код', 'Наименование', 'Категория', 'Марка', 'Модель',
            'Модификация', 'Год_выпуска_от', 'Год_выпуска_до',
            'Цена', 'Состояние', 'Описание',
            'URL_фото', 'URL_фото_2', 'URL_фото_3', 'URL_фото_4',
            'URL_фото_5', 'URL_фото_6', 'URL_фото_7', 'URL_фото_8',
            'URL_фото_9', 'URL_фото_10'
        ]
        output.write(';'.join(headers) + '\n')

        for p in products:
            year_from = ''
            year_to = ''
            if p.get('year'):
                parts = p['year'].replace('—', '-').split('-')
                year_from = parts[0].strip()
                year_to = parts[1].strip() if len(parts) > 1 else year_from

            cond = 'Б/у'
            if p.get('condition', '').lower() == 'новый':
                cond = 'Новое'

            photos = p.get('photos', [])
            if not photos and p.get('photo'):
                photos = [p['photo']]

            row = [
                str(p.get('id', '')),
                p.get('name', ''),
                p.get('category', ''),
                p.get('brand', ''),
                p.get('model', ''),
                p.get('body', ''),
                year_from, year_to,
                str(p.get('price', '')),
                cond,
                p.get('desc', ''),
            ]
            for i in range(10):
                row.append(photos[i] if i < len(photos) else '')

            safe_row = []
            for val in row:
                val = str(val).replace(';', ',').replace('\n', ' ').replace('"', "'")
                safe_row.append(f'"{val}"')

            output.write(';'.join(safe_row) + '\n')

        csv_content = output.getvalue()
        with open(DROM_CSV_FILE, 'w', encoding='utf-8-sig') as f:
            f.write(csv_content)
        print(f"🔄 CSV обновлён: {len(products)} товаров")
        return len(products)
    except Exception as e:
        print(f"❌ Ошибка генерации CSV: {e}")
        return 0


# ============ ОБЩИЕ ФУНКЦИИ ДЛЯ ZIP/CSV ============
def build_csv_content(products):
    output = io.StringIO()
    output.write('\ufeff')

    headers = [
        'Код', 'Наименование', 'Категория', 'Марка', 'Модель',
        'Модификация', 'Год_выпуска_от', 'Год_выпуска_до',
        'Цена', 'Состояние', 'Описание',
        'URL_фото', 'URL_фото_2', 'URL_фото_3', 'URL_фото_4',
        'URL_фото_5', 'URL_фото_6', 'URL_фото_7', 'URL_фото_8',
        'URL_фото_9', 'URL_фото_10'
    ]
    output.write(';'.join(headers) + '\n')

    for p in products:
        year_from = ''
        year_to = ''
        if p.get('year'):
            parts = p['year'].replace('—', '-').split('-')
            year_from = parts[0].strip()
            year_to = parts[1].strip() if len(parts) > 1 else year_from

        cond = 'Б/у'
        if p.get('condition', '').lower() == 'новый':
            cond = 'Новое'

        photos = p.get('photos', [])
        if not photos and p.get('photo'):
            photos = [p['photo']]

        row = [
            str(p.get('id', '')),
            p.get('name', ''),
            p.get('category', ''),
            p.get('brand', ''),
            p.get('model', ''),
            p.get('body', ''),
            year_from, year_to,
            str(p.get('price', '')),
            cond,
            p.get('desc', ''),
        ]
        for i in range(10):
            row.append(photos[i] if i < len(photos) else '')

        safe_row = []
        for val in row:
            val = str(val).replace(';', ',').replace('\n', ' ').replace('"', "'")
            safe_row.append(f'"{val}"')

        output.write(';'.join(safe_row) + '\n')

    return output.getvalue()


def copy_photos_to_dir(products, photos_dir):
    photo_counter = 0
    for p in products:
        photos = p.get('photos', [])
        if not photos and p.get('photo'):
            photos = [p['photo']]

        for photo_url in photos[:10]:
            if photo_url and photo_url.startswith('/uploads/'):
                local_path = os.path.join(BASE_DIR, photo_url.lstrip('/'))
                if os.path.exists(local_path):
                    photo_counter += 1
                    ext = os.path.splitext(local_path)[1].lower()
                    if ext not in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
                        ext = '.jpg'

                    filename = f"photo_{photo_counter}{ext}"
                    dest_path = os.path.join(photos_dir, filename)

                    try:
                        if HAS_PIL:
                            with Image.open(local_path) as img:
                                if img.mode in ('RGBA', 'P'):
                                    img = img.convert('RGB')
                                if max(img.size) > 1200:
                                    img.thumbnail((1200, 1200), Image.LANCZOS)
                                if ext in ['.jpg', '.jpeg']:
                                    img.save(dest_path, 'JPEG', quality=75, optimize=True)
                                elif ext == '.png':
                                    img.save(dest_path, 'PNG', optimize=True)
                                else:
                                    img.save(dest_path, quality=75)
                        else:
                            shutil.copy2(local_path, dest_path)
                    except Exception as e:
                        print(f"⚠️ Ошибка обработки фото: {e}")
                        shutil.copy2(local_path, dest_path)

                    p['_photo_relative'] = f"photos/{filename}"
                else:
                    p['_photo_relative'] = ''
            elif photo_url and photo_url.startswith('http'):
                p['_photo_relative'] = photo_url
            else:
                p['_photo_relative'] = ''

    return photo_counter


def build_zip(products, download_name='drom_export.zip'):
    temp_dir = os.path.join(BASE_DIR, 'temp_drom_export')
    photos_dir = os.path.join(temp_dir, 'photos')

    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir)
    os.makedirs(photos_dir, exist_ok=True)

    photo_counter = copy_photos_to_dir(products, photos_dir)

    csv_content = build_csv_content(products)
    csv_path = os.path.join(temp_dir, 'drom_export.csv')
    with open(csv_path, 'w', encoding='utf-8-sig') as f:
        f.write(csv_content)

    zip_path = os.path.join(temp_dir, download_name)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(csv_path, 'drom_export.csv')
        for filename in os.listdir(photos_dir):
            file_path = os.path.join(photos_dir, filename)
            zipf.write(file_path, f'photos/{filename}')

    zip_size = os.path.getsize(zip_path)
    print(f"✅ ZIP создан: {len(products)} товаров, {photo_counter} фото, {zip_size/1024/1024:.2f} МБ")

    return zip_path, temp_dir


def cleanup_temp(temp_dir):
    if temp_dir and os.path.exists(temp_dir):
        import threading
        def _cleanup():
            import time
            time.sleep(600)
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
            except:
                pass
        threading.Thread(target=_cleanup, daemon=True).start()


# ============ API: ТОВАРЫ ============
@app.route('/')
def index():
    return send_from_directory('static', 'index.html')


@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOADS_DIR, filename)


@app.route('/api/products', methods=['GET'])
def get_products():
    try:
        return jsonify(load_products())
    except Exception as e:
        print(f"Ошибка GET /api/products: {e}")
        return jsonify([]), 200


@app.route('/api/products', methods=['POST'])
def add_product():
    try:
        data = request.get_json(force=True, silent=True)
        if not data:
            return jsonify({'error': 'Нет данных'}), 400

        products = load_products()
        max_id = max([p.get('id', 0) for p in products], default=0)

        new_product = {
            'id': max_id + 1,
            'name': data.get('name', ''),
            'brand': data.get('brand', ''),
            'model': data.get('model', ''),
            'year': data.get('year', ''),
            'body': data.get('body', ''),
            'engines': data.get('engines', ''),
            'price': int(data.get('price', 0)),
            'qty': int(data.get('qty', 1)),
            'condition': data.get('condition', 'б.у'),
            'drom': True,
            'date': datetime.now().strftime('%d.%m.%Y'),
            'time': datetime.now().strftime('%H:%M'),
            'photos': data.get('photos', []),
            'oem': data.get('oem', ''),
            'desc': data.get('desc', ''),
            'category': data.get('category', ''),
            'subCategory': data.get('subCategory', '')
        }

        products.insert(0, new_product)
        save_products(products)
        generate_drom_csv()
        print(f"✅ Добавлен товар ID {new_product['id']}: {new_product['name']}")
        return jsonify({'success': True, 'product': new_product, 'id': new_product['id']}), 201
    except Exception as e:
        print(f"❌ Ошибка добавления: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/products/<int:pid>', methods=['PUT'])
def update_product(pid):
    try:
        data = request.get_json(force=True, silent=True)
        products = load_products()
        for i, p in enumerate(products):
            if p['id'] == pid:
                products[i].update(data)
                save_products(products)
                generate_drom_csv()
                return jsonify({'success': True, 'product': products[i]})
        return jsonify({'error': 'Не найдено'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/products/<int:pid>', methods=['DELETE'])
def delete_product(pid):
    try:
        products = load_products()
        products = [p for p in products if p['id'] != pid]
        save_products(products)
        generate_drom_csv()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/products/<int:pid>/sold', methods=['POST'])
def mark_sold(pid):
    try:
        products = load_products()
        sold = load_sold()
        for i, p in enumerate(products):
            if p['id'] == pid:
                product = products.pop(i)
                product['sold'] = True
                sold.insert(0, product)
                save_products(products)
                save_sold(sold)
                generate_drom_csv()
                return jsonify({'success': True})
        return jsonify({'error': 'Не найдено'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/sold', methods=['GET'])
def get_sold():
    try:
        return jsonify(load_sold())
    except:
        return jsonify([]), 200


@app.route('/api/sold', methods=['POST'])
def update_sold():
    try:
        data = request.get_json(force=True, silent=True)
        if data is not None:
            save_sold(data)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/sold/<int:pid>', methods=['POST'])
def restore_product(pid):
    try:
        products = load_products()
        sold = load_sold()
        for i, p in enumerate(sold):
            if p['id'] == pid:
                product = sold.pop(i)
                product.pop('sold', None)
                products.insert(0, product)
                save_products(products)
                save_sold(sold)
                generate_drom_csv()
                return jsonify({'success': True})
        return jsonify({'error': 'Не найдено'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/upload', methods=['POST'])
def upload_file():
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'Нет файла'}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'Пустое имя'}), 400
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            name, ext = os.path.splitext(filename)
            filename = f"{name}_{int(datetime.now().timestamp())}{ext}"
            filepath = os.path.join(UPLOADS_DIR, filename)
            file.save(filepath)
            url = f"/uploads/{filename}"
            print(f"📷 Загружено: {filename}")
            return jsonify({'success': True, 'url': url})
        return jsonify({'error': 'Недопустимый формат'}), 400
    except Exception as e:
        print(f"❌ Ошибка загрузки фото: {e}")
        return jsonify({'error': str(e)}), 500


# ============ API: ЭКСПОРТ ============
@app.route('/api/export/csv', methods=['GET'])
def export_csv():
    generate_drom_csv()
    return send_from_directory(STATIC_DIR, 'drom_export.csv',
                              mimetype='text/csv; charset=utf-8',
                              as_attachment=True,
                              download_name='drom_export.csv')


@app.route('/api/export/drom', methods=['GET'])
def export_drom():
    generate_drom_csv()
    return send_from_directory(STATIC_DIR, 'drom_export.csv',
                              mimetype='text/csv; charset=utf-8',
                              as_attachment=True,
                              download_name='drom_export.csv')


@app.route('/drom_export.csv')
def serve_drom_csv():
    if not os.path.exists(DROM_CSV_FILE):
        generate_drom_csv()
    return send_from_directory(STATIC_DIR, 'drom_export.csv',
                              mimetype='text/csv; charset=utf-8')


@app.route('/api/export/drom-zip', methods=['POST'])
def export_selected_zip():
    try:
        data = request.get_json(force=True, silent=True) or {}
        ids = data.get('ids', [])

        if not ids:
            return jsonify({'error': 'Не выбраны товары'}), 400

        all_products = load_products()
        products = [p for p in all_products if p.get('id') in ids]

        if not products:
            return jsonify({'error': 'Товары не найдены'}), 404

        print(f"📦 ZIP для {len(products)} выбранных товаров из {len(all_products)}")

        zip_path, temp_dir = build_zip(products, f'drom_{len(products)}_tovarov.zip')

        from flask import make_response
        resp = send_file(
            zip_path,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f'drom_{len(products)}_tovarov.zip'
        )
        cleanup_temp(temp_dir)
        return resp

    except Exception as e:
        print(f"❌ Ошибка ZIP: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/export/drom-csv', methods=['POST'])
def export_selected_csv():
    try:
        data = request.get_json(force=True, silent=True) or {}
        ids = data.get('ids', [])

        if not ids:
            return jsonify({'error': 'Не выбраны товары'}), 400

        all_products = load_products()
        products = [p for p in all_products if p.get('id') in ids]

        if not products:
            return jsonify({'error': 'Товары не найдены'}), 404

        csv_content = build_csv_content(products)
        csv_path = os.path.join(STATIC_DIR, 'drom_selected.csv')
        with open(csv_path, 'w', encoding='utf-8-sig') as f:
            f.write(csv_content)

        print(f"✅ CSV: {len(products)} товаров")

        return send_file(csv_path, mimetype='text/csv; charset=utf-8',
                        as_attachment=True, download_name=f'drom_{len(products)}.csv')
    except Exception as e:
        print(f"❌ Ошибка CSV: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/export/drom-zip-all', methods=['GET'])
def export_all_zip():
    try:
        products = load_products()

        if not products:
            return jsonify({'error': 'Нет товаров'}), 400

        print(f"📦 ZIP всех {len(products)} товаров")

        zip_path, temp_dir = build_zip(products, 'drom_export_all.zip')

        resp = send_file(zip_path, mimetype='application/zip',
                        as_attachment=True, download_name='drom_export_all.zip')
        cleanup_temp(temp_dir)
        return resp

    except Exception as e:
        print(f"❌ Ошибка: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============ ЗАПУСК ============
if __name__ == '__main__':
    print("=" * 50)
    print("👑 Crown Service Server")
    print("=" * 50)
    print(f"📁 База: {DATA_DIR}")
    print(f"📷 Фото: {UPLOADS_DIR}")
    print(f"📤 CSV: {DROM_CSV_FILE}")
    print(f"🌐 http://localhost:5000")
    print("=" * 50)
    print("НЕ ЗАКРЫВАЙТЕ это окно!")
    print("=" * 50)

    products = load_products()
    print(f"📦 Загружено {len(products)} товаров")
    load_sold()
    generate_drom_csv()

    app.run(host='0.0.0.0', port=5000, debug=False)