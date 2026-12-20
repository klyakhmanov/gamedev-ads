"""Собирает зеркало базы, архивы и проверочные страницы из references скилла.
Запуск: python3 tools/build_site.py <папка скилла> <папка сборки>. Каталог dist/ обновляет tools/update_dist.py."""
from support import register, tools
from release import MIRROR, metadata, write_package, check_revision
import re, sys, html, pathlib, shutil, markdown
src, out = map(pathlib.Path, sys.argv[1:3]); out.mkdir(parents=True, exist_ok=True)
ref = src/'references'
# Зеркало базы для скилла — раздел сайта, куда tools/sync_site.py копирует dist/.
BASE = MIRROR
# Страницы HTML собираются для проверки ссылок и якорей, в репозиторий не кладутся.
SITE = MIRROR
PAGES={
 'platforms':('Где запрещена реклама игры в 2026–2027 годах','Статус Twitch, Steam, Telegram, YouTube, Discord, Itch.io, TikTok и других площадок для рекламы игры в России.','Площадки'),
 'scenarios':('Можно ли: типовые ситуации с рекламой игры','Стример на Twitch, ключи для обзорщиков, свой Telegram, розыгрыш, издатель, реклама за рубеж: что можно по закону о рекламе.','Ситуации'),
 'norms':('Штрафы и нормы о рекламе игр','Суммы штрафов для физлица, ИП и ООО, erid, запрет рекламы на ограниченных площадках, открытые вопросы.','Штрафы и нормы'),
 'practice':('Дела о рекламе на запрещённых площадках','Решения УФАС и судов 2025–2026 годов и выводы для игровой студии.','Практика'),
 'templates':('Письмо с ключом, пункты договора, бриф: готовые тексты','Письмо прессе с ключом Steam, пункты договора со стримером и издателем, действия при запросе ФАС.','Готовые тексты'),
}
PFX={'P':'platforms','S':'scenarios','N':'norms','D':'practice','T':'templates'}
CSS='''body{overflow-wrap:anywhere;max-width:46rem;margin:0 auto;padding:1.5rem 1rem 4rem;font:1.05rem/1.6 system-ui,sans-serif;color:#1d1d1b;background:#fff}
a{color:#0b57a4}nav{display:flex;flex-wrap:wrap;gap:.4rem 1rem;margin-bottom:1.5rem;font-size:.95rem}h1{font-size:1.8rem;line-height:1.25}h2{margin-top:2.5rem}h3{margin-top:2rem}
:target{background:#fff3c4}.t{overflow-x:auto}table{border-collapse:collapse;font-size:.92rem;min-width:38rem}td,th{overflow-wrap:normal;border:1px solid #ccc;padding:.45rem .6rem;vertical-align:top;text-align:left}
blockquote{margin:1rem 0;padding:.2rem 1rem;border-left:3px solid #bbb}code{overflow-wrap:anywhere}footer{margin-top:3rem;border-top:1px solid #ccc;padding-top:1rem;font-size:.95rem}
@media(prefers-color-scheme:dark){body{background:#161616;color:#e6e6e6}a{color:#8ab8ee}td,th,footer{border-color:#444}:target{background:#4a3f10}}'''
def nav(cur):
    items=[('index','Начало')]+[(k,v[2]) for k,v in PAGES.items()]
    return '<nav>'+''.join(f'<span aria-current="page">{t}</span>' if k==cur else f'<a href="{"./" if k=="index" else k+".html"}">{t}</a>' for k,t in items)+'</nav>'
def page(key,title,desc,body):
    canon=SITE if key=='index' else f'{SITE}{key}.html'
    return f'''<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title><meta name="description" content="{html.escape(desc)}"><link rel="canonical" href="{canon}"><style>{CSS}</style></head><body>{nav(key)}<main>{body}</main><footer>Автор: <a href="https://lyakhmanov.ru/">Кирилл Ляхманов</a>, юрист по IP и IT. Вопрос или ошибка в базе: <a href="https://t.me/lyakirill">@lyakirill</a>.<br>Instagram, Facebook и WhatsApp принадлежат Meta. Meta признана в РФ экстремистской организацией, её деятельность по продуктам Instagram и Facebook запрещена.</footer></body></html>'''
def convert(md, page_key=None):
    b=markdown.markdown(md,extensions=['tables','sane_lists','nl2br'])
    b=re.sub(r'<li>\[ \] ','<li>☐ ',b)
    b=re.sub(r'<h([23])>([NDST]-\d+)\.',lambda m:f'<h{m[1]} id="{m[2].lower()}">{m[2]}.',b)
    b=re.sub(r'<tr>\s*<td>(P-[A-Z]+)</td>',lambda m:f'<tr id="{m[1].lower()}"><td>{m[1]}</td>',b)
    b=b.replace('<table>','<div class="t"><table>').replace('</table>','</table></div>')
    parts=re.split(r'(<a .*?</a>|<[^>]+>)',b); head=False
    for i,x in enumerate(parts):
        if re.match(r'<h[1-3]',x): head=True
        elif re.match(r'</h[1-3]',x): head=False
        elif not x.startswith('<'):
            x=re.sub(r'(https?://[^\s<,]+[^\s<,.;)])',r'<a href="\1">\1</a>',x)
            if not head:
                x=re.sub(r'(?<![\w/#-])([NDST])-(\d{1,2})(?![\w-])',lambda m:f'<a href="{PFX[m[1]]}.html#{m[0].lower()}">{m[0]}</a>',x)
                if page_key!='platforms':
                    x=re.sub(r'(?<![\w/#-])(P-[A-Z]+)(?![\w-])',lambda m:f'<a href="{PFX["P"]}.html#{m[1].lower()}">{m[1]}</a>',x)
            parts[i]=x
    return ''.join(parts)
meta, records = metadata(src)
check_revision(out / "index.md", meta, records)
date = meta['base_checked']
manifest = '\n'.join(
    f'- {BASE}{name} | {checked} | SHA-256 {digest}'
    for name, (checked, digest) in records.items()
)
write_package(src, out)
sources = register(ref)
(out/'sources.md').write_text(sources, encoding='utf-8')
(out/'sources.html').write_text(page('sources','Источники справочников',
    'Ссылки на документы, даты и предмет проверки.', convert(sources)), encoding='utf-8')
(out/'tools.html').write_text(page('tools', 'Проверка рекламы игры',
    'Статус площадки, письмо с ключом Steam на двух языках и размер штрафа.', tools(ref, meta)), encoding='utf-8')
for k,(t,d,_) in PAGES.items():
    md=(ref/f'{k}.md').read_text(encoding='utf-8'); md=re.sub(r'^# .*',f'# {t}',md,count=1)
    (out/f'{k}.html').write_text(page(k,t,d,convert(md, k) +
        '<p><a href="tools.html">Проверить площадку, составить письмо или оценить штраф</a> · '
        '<a href="sources.html">Источники и даты сверки</a></p>'), encoding='utf-8')
    if k in('platforms','norms','practice'): shutil.copy(ref/f'{k}.md',out/f'{k}.md')
(out/'index.md').write_text(f'''# База по рекламе игр в РФ

Проверено: {date}
Версия: {meta['version']}
Ревизия: {meta['revision']}

Комплект данных. Для каждого файла приведены адрес, дата проверки и контрольная сумма исходного файла.

{manifest}
''', encoding='utf-8')
body=f'''<h1>Реклама игры в России: что можно и что нельзя</h1><p>Перед запуском проверьте статус площадки, маркировку и содержание объявления. <a href="norms.html#n-02">Позиция ФАС по Telegram и YouTube</a> и сроки переходного периода приведены отдельно. Здесь собрано то, что нужно инди-команде без юриста: статусы площадок, суммы, дела и готовые тексты.</p>
<ul><li><a href="scenarios.html">Моя ситуация: можно или нет</a></li><li><a href="platforms.html">Статус площадки</a></li><li><a href="norms.html">Сколько стоит ошибка</a></li><li><a href="practice.html">За что уже наказали</a></li><li><a href="templates.html">Письмо с ключом, договор, запрос ФАС</a></li></ul>
<h2>Скилл для ИИ-ассистента</h2><p>Скилл в открытом формате Agent Skills: папка с инструкцией SKILL.md, справочниками и двумя скриптами на Python. Он не привязан к одному ассистенту.</p>
<ul><li>Ассистент или агент умеет подключать скиллы: <a href="gamedev-ru-ad-compliance-audit.zip" download>скачайте архив</a> и распакуйте папку туда, где он ищет скиллы. Для Claude есть тот же архив <a href="gamedev-ru-ad-compliance-audit.skill" download>в формате .skill</a>.</li>
<li>Скиллы не поддерживаются, но можно создать проект с файлами: загрузите в проект SKILL.md и пять файлов из references, а в инструкции проекта напишите «Отвечай по SKILL.md из файлов проекта». Без запуска кода примерный расчёт штрафа ассистент сделает по таблице вручную.</li></ul>
<p>Опишите ему рекламу своими словами — он разберёт ситуацию по справочникам, назовёт основания простыми словами и укажет дату базы. Скилл сравнивает обновления со встроенной базой. В подписи ответа он указывает автора методики и ссылку на этот сайт. Данные о вашей игре он сюда не передаёт, но сервер видит обычные сведения о запросе страницы.</p>
<p>Версия {meta["version"]}. Самая ранняя проверка справочников: {date}. Ведомства меняют позицию быстро, поэтому статус площадки сверяйте в день оплаты.</p>'''
(out/'index.html').write_text(page('index','Реклама игры в России: что можно в 2027 году','Справочник для инди-студий: запрещённые площадки, штрафы, практика и готовые тексты.',body), encoding='utf-8')
print('ok',sorted(p.name for p in out.iterdir()))
