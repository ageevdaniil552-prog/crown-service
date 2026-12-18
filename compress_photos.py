import os
from PIL import Image

uploads_dir = 'uploads'
max_size = 800

total_before = 0
total_after = 0

for filename in os.listdir(uploads_dir):
    if filename.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
        filepath = os.path.join(uploads_dir, filename)
        try:
            with Image.open(filepath) as img:
                if img.mode in ('RGBA', 'P'):
                    img = img.convert('RGB')
                if max(img.size) > max_size:
                    img.thumbnail((max_size, max_size), Image.LANCZOS)
                img.save(filepath, 'JPEG', quality=70, optimize=True)
                total_after += os.path.getsize(filepath)
        except Exception as e:
            print(f'Ошибка {filename}: {e}')

print(f'Готово! Новый размер: {total_after/1024/1024:.1f} МБ')