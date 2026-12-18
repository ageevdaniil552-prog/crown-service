import re

with open('csv/drom_export.csv', 'r', encoding='utf-8') as f:
    content = f.read()

# Заменяем все ссылки razbir.ru на github.io
content = re.sub(
    r'https://1158\.razbir\.ru/uploads/[^";\s]+',
    lambda m: 'https://ageevdaniil552-prog.github.io/crown-service/uploads/' + m.group(0).split('/')[-1],
    content
)

with open('csv/drom_export.csv', 'w', encoding='utf-8') as f:
    f.write(content)

print('Ссылки заменены!')