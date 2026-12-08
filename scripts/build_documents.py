"""Build the Kazakh defense documents from the workspace artifacts."""
import json
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.shared import Inches as DocInches, Pt as DocPt, RGBColor as DocColor
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
METRICS = DOCS / "metrics.json"
DATA = json.loads(METRICS.read_text()) if METRICS.exists() else None
APP_SHOTS = DOCS / "screenshots"
MOCK_SHOTS = DOCS / "mockup" / "screenshots"
ACTUAL_SHOTS = all((APP_SHOTS / f"{name}-1440.png").exists() for name in ("submit", "result", "operator"))
AUTO_SHARE = (DATA["test"] - DATA["review_count"]) / DATA["test"] if DATA else 0.8
WITH_TOOL = 100 * (AUTO_SHARE * 1 + (1 - AUTO_SHARE) * 3)
SAVED = 300 - WITH_TOOL


def kz_number(value):
    return f"{value:.1f}".replace(".", ",")


TITLE = "Smart City: қала тұрғындарының өтініштерін талдайтын интеллектуалды жүйе"
UNIVERSITY = "М. Тынышбаев атындағы ALT университеті"
DEPARTMENT = "«Технологиялар» мектебі, «Компьютерлік ғылымдар» департаменті"
TEAM = ("Ақылбекұлы К.", "Қанжарбекұлы И.", "Мулдабергенов М.", "Қуат Ш.")
TEACHER = "Махашева Н."
FONT = "Arial"
INK = "182B3D"
BLUE = "184F85"
SOFT = "EAF2FA"
MUTED = "485E71"
PAPER = "F4F7FA"
WHITE = "FFFFFF"
HEADINGS = [
    "Жобаның тақырыбы", "Қандай мәселе шешіледі?", "Жобаның мақсаты",
    "Жобаның пайдаланушылары", "Жасанды интеллект қалай қолданылады?",
    "Қандай деректер қажет?", "Жоба қандай қызметтерді орындайды?",
    "Қандай технологиялар қолданылады?", "Жобаның интерфейсі қандай болады?",
    "Жобаны орындау кезеңдері", "Команда мүшелерінің міндеттері", "Күтілетін нәтиже",
    "Жобаның пайдасы", "Мүмкін болатын қиындықтар", "Жобаның демонстрациясы",
]
TECH = [
    ("Python", "Сервер, деректерді дайындау және модельді оқыту."),
    ("FastAPI", "Веб-интерфейс пен өтініштер API-сын ұсыну."),
    ("Uvicorn", "FastAPI серверін жергілікті іске қосу."),
    ("HTML, CSS, JavaScript", "Үш экранды көрсету және пайдаланушы әрекеттерін өңдеу."),
    ("Pandas", "CSV деректерін оқу және бағалау кестесін дайындау."),
    ("Scikit-learn", "Символдық TF-IDF, логистикалық регрессия және модельді бағалау."),
    ("SQLite", "Өтініштерді, мәртебелерді және қызмет ұсыныстарын жергілікті сақтау."),
    ("Plotly", "Оператор панеліндегі санат диаграммасын жергілікті көрсету."),
    ("Gemini API / OpenAI API", "Кілт пен пайдаланушы келісімі болғанда фотоға қосымша сипаттама беру."),
]
WORK = [
    ("1", "Мәселені, пайдаланушыларды және сценарийді нақтылау", TEAM[0], "1-апта"),
    ("2", "Жасанды деректерді дайындау және белгілеу", TEAM[1], "1-апта"),
    ("3", "Модельді оқыту, бөлек топтармен тексеру", TEAM[2], "2-апта"),
    ("4", "Интерфейс, API және дерекқорды әзірлеу", f"{TEAM[3]}, {TEAM[2]}", "2-апта"),
    ("5", "Сынақ, есеп, презентация және қорғау", "Барлық топ", "3-апта"),
]
ROLES = [
    (TEAM[0], "Жоба жетекшісі, баяндамашы", "Талаптарды, мерзімді, құжаттарды және қорғау барысын үйлестіреді."),
    (TEAM[1], "Деректерді жинаушы, тестілеуші", "Екі тілдегі жасанды мәтіндерді дайындайды, топтардың бөлінуін және деректер қауіпсіздігін тексереді."),
    (TEAM[2], "Бағдарламалаушы, ЖИ моделін жасаушы", "Мәтін моделін, бағалауды, FastAPI қызметін және SQLite сақталуын іске асырады."),
    (TEAM[3], "Интерфейс дизайнері, тестілеуші", "Үш экранды, диаграмманы және аудан сызбасын жасап, браузер сценарийін тексереді."),
]
RISKS = [
    ("Деректердің жеткіліксіз болуы", "Екі тілде әр санатқа бірнеше тәуелсіз мәтін үлгісін жасау және кейін рұқсат етілген аноним деректермен кеңейту."),
    ("AI моделінің қате жауап беруі", "Сенім шегінен төмен нәтиже операторға түседі. Оператор санат пен басымдықты түзете алады."),
    ("API немесе интернеттің болмауы", "Мәтінді жіктеу, өтініш сақтау, карта сызбасы мен диаграмма жергілікті жұмыс істейді. Фото талдауы өткізіледі."),
    ("Жеке деректердің таралу қаупі", "Ашық есептерде жасанды мысалдар ғана пайдаланылады, мекенжай мен сипаттама қоғамдық жиынтыққа шықпайды. Фотоға бөлек келісім алынады."),
    ("Қазақ тілін танудағы қиындықтар", "Символдық n-граммалар жалғаулар мен жазу нұсқаларын қамтиды. Екі тілдегі қателер бөлек тексеріледі."),
]
DEMO = [
    "«Өтініш беру» бетін ашып, «Үлгіні толтыру» арқылы Әуезов ауданындағы жол шұңқыры туралы жасанды өтінішті енгізу.",
    "«Талдауға жіберу» батырмасын басып, өтініш кодын, санатты, басымдықты, ұсынылған қызмет пен келесі қадамды көрсету.",
    "Оператор панелінде жиынтықты, санат диаграммасын, аудан сызбасын және сүзгіден өткен өтініштер кестесін көрсету.",
    "Өтінішті ашып, мәртебесін «Қаралуда» деп сақтау. Нәтиже бетінде кодпен сол мәртебені қайта табу.",
    "Санаты анық емес екінші мәтінді жіберіп, қолмен тексеру кезегін көрсету. Кілт бар болса, фотосуреттің қосымша сипаттамасын көрсету.",
]


def screenshot_path(name):
    return (APP_SHOTS if ACTUAL_SHOTS else MOCK_SHOTS) / f"{name}-1440.png"


def add_table(doc, headers, rows):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Light Shading Accent 1"
    for cell, value in zip(table.rows[0].cells, headers):
        cell.text = value
        cell.paragraphs[0].runs[0].bold = True
    for row in rows:
        for cell, value in zip(table.add_row().cells, row):
            cell.text = value
    return table


def build_plan():
    doc = Document()
    section = doc.sections[0]
    section.page_width = DocInches(8.27)
    section.page_height = DocInches(11.69)
    section.top_margin = section.bottom_margin = DocInches(.78)
    section.left_margin = section.right_margin = DocInches(.82)
    for name, size, color in (("Normal", 10.5, INK), ("Title", 27, INK), ("Heading 1", 15, BLUE), ("Caption", 9, MUTED)):
        style = doc.styles[name]
        style.font.name = FONT
        style.font.size = DocPt(size)
        style.font.color.rgb = DocColor.from_string(color)
    doc.styles["Normal"].paragraph_format.space_after = DocPt(6)
    doc.core_properties.title = TITLE
    doc.core_properties.author = ", ".join(TEAM)
    doc.add_paragraph("Қазақстан Республикасы Ғылым және жоғары білім министрлігі")
    doc.add_paragraph(UNIVERSITY)
    doc.add_paragraph(DEPARTMENT)
    doc.add_heading(TITLE, 0)
    doc.add_paragraph("«Жасанды интеллект» пәні бойынша кейс-жобаның жоспары")
    add_table(doc, ("Деректеме", "Мәлімет"), [
        ("Орындағандар", "\n".join(TEAM)),
        ("Топ", "[Топты енгізіңіз]"),
        ("Тексерген", TEACHER),
        ("Қорғау күні", "[Қорғау күнін енгізіңіз]"),
        ("Қала және жыл", "Алматы, 2026"),
    ])
    doc.add_page_break()

    def part(number, *paragraphs):
        doc.add_heading(f"{number}. {HEADINGS[number-1]}", 1)
        for paragraph in paragraphs:
            doc.add_paragraph(paragraph)

    part(1, f"«{TITLE}».")
    part(2,
         "Жолдағы шұңқыр, қоқыс, көше жарығы, су және жылу туралы өтініштер қолмен сұрыпталғанда уақыт кетеді. Санаты дұрыс анықталмаған өтініш басқа қызметке түсіп, қайта бағытталады.",
         "Бұл қала тұрғындарының жауап алу мерзіміне, оператордың жұмыс жүктемесіне және қызмет басшысының мәселелерді басымдықпен бөлуіне әсер етеді. Дұрыс алғашқы бағыттау шұғыл мәселенің кешігу қаупін азайтады.")
    part(3, "Алматы тұрғындарының қазақша және орысша өтініштерін бес санатқа бөліп, басымдығын белгілейтін және жауапты қызметті ұсынатын веб-прототип әзірлеу. Оператор өтініштің мәртебесін жаңарта алады, ал тұрғын мәртебе тарихын кодпен тексереді.")
    part(4)
    add_table(doc, ("Пайдаланушы", "Қолдану мақсаты"), [
        ("Қала тұрғыны", "Мәселе туралы хабарлау және өтініш мәртебесін кодпен тексеру."),
        ("Жауапты ұйым қызметкері", "Кезекті қарау, ұсынысты түзету және мәртебені жаңарту."),
        ("Қызмет басшысы", "Санаттар, аудандар және мәртебелер бойынша жиынтықты бақылау."),
    ])
    part(5,
         "Модель мәтінді талдап, өтініштің санатын болжайды. Символдық TF-IDF мәтінді белгілерге айналдырады, ал логистикалық регрессия әр санатқа ықтималдық береді. Ең үлкен ықтималдық 0,62-ден төмен болса, өтініш операторға жіберіледі.",
         "Басымдық мәтіндегі қауіп пен қызметтің тоқтауын білдіретін белгілер бойынша анықталады. Санатқа сәйкес қызмет пен келесі әрекет ережелер кестесінен ұсынылады. API кілті мен келісім бар кезде фотоға қосымша сипаттама беріледі. Жүйе құжат құрастырмайды және еркін сұрақтарға жауап бермейді.")

    doc.add_page_break()
    count = DATA["total"] if DATA else 720
    sizes = f" Топ бойынша бөлу нәтижесі: оқытуға {DATA['train']}, тестілеуге {DATA['test']} мәтін." if DATA else ""
    part(6,
         f"Дереккөз — команда құрастырған қазақша және орысша жасанды өтініштер. UTF-8 CSV файлына {count} мәтін, санат, тіл және үлгі тобы жазылады.{sizes} Бір топтың мәтіндері оқыту мен тестке араласпайды.",
         "Оқыту жиынында шын адамның аты-жөні, телефоны немесе басқа жеке деректері қолданылмайды. Қосымшада аудан, мәселе орны мен сипаттамасы алынады. Тұрғынға жеке деректерді қоспау ескертіледі. Бірегей кодпен ашылатын мәртебе беті мекенжай мен бастапқы мәтінді көрсетпейді.",
         "Өтініштер жергілікті SQLite файлында сақталады. Фото базаға жазылмайды. Оператор панелі тек жергілікті құрылғыға ашылады және кіру кодын баптауға болады. Gemini API немесе OpenAI API қызметіне фото тек арнайы келісім мен .env кілті болғанда жіберіледі. Сынақта жасанды мәтін мен фото қолданылады. Нақты енгізу алдында рөлдік қолжетімділік, HTTPS және жою мерзімі енгізілуі керек.")
    part(7)
    for item in [
        "Аудан, мекенжай, сипаттама және қажет болса фото арқылы өтініш қабылдау.",
        "Санат, басымдық, қызмет ұсынысы мен келесі қадамды көрсету.",
        "Сенімі төмен өтінішті оператор тексеруіне жіберу және санатты түзету.",
        "Аудан сызбасын, диаграмманы, бөлек тексеру кезегін, іздеу мен сүзгілерді көрсету және сүзілген CSV есебін жүктеу.",
        "Мәртебені өзгерістер тарихымен сақтау және тұрғынға код пен жүктелетін түбіртек беру.",
    ]:
        doc.add_paragraph(item, "List Bullet")
    part(8)
    add_table(doc, ("Технология", "Қолданылуы"), TECH)

    doc.add_page_break()
    part(9,
         "Бұл — ноутбук пен телефонға бейімделген қазақ тіліндегі веб-қосымша. Үш экран: өтініш беру, талдау нәтижесі және оператор панелі.",
         "Тұрғын аудан, мекенжай, қазақша не орысша сипаттама және қалауы бойынша фото енгізеді. Жүйе өтініш кодын, санатты, басымдықты, қызметті, ұсынысты және мәртебені көрсетеді. Оператор кестені іздей алады, сүзгіден өткізеді және мекенжайы мен сипаттамасы жоқ CSV есебін жүктейді.")
    captions = {"submit": "Өтініш беру", "result": "Талдау нәтижесі", "operator": "Оператор панелі"}
    for index, (name, caption) in enumerate(captions.items(), 1):
        if index == 3:
            doc.add_page_break()
        width = 4.8 if index < 3 else 6.45
        doc.add_picture(str(screenshot_path(name)), width=DocInches(width))
        kind = "жұмыс істейтін интерфейс" if ACTUAL_SHOTS else "HTML макеті"
        doc.add_paragraph(f"{index}-сурет. {caption} · {kind}. Деректер жасанды.", "Caption")
    if ACTUAL_SHOTS:
        gallery = doc.add_table(rows=1, cols=3)
        for cell, name in zip(gallery.rows[0].cells, captions):
            cell.paragraphs[0].add_run().add_picture(str(MOCK_SHOTS / f"{name}-1440.png"), width=DocInches(1.99))
        doc.add_paragraph("4-сурет. Қолданба жасалғанға дейінгі үш HTML макеті.", "Caption")

    doc.add_page_break()
    part(10, "Жұмыс үш аптаға жоспарланды.")
    add_table(doc, ("Кезең", "Жұмыс", "Жауапты", "Мерзім"), WORK)
    part(11, "Міндеттер төрт студентке бөлінді. Қорғауға барлық студент қатысады.")
    add_table(doc, ("Студент", "Рөл", "Нақты міндет"), ROLES)
    outcome = "Жұмыс істейтін веб-қосымша, үйретілген жіктеу алгоритмі, жасанды CSV жиыны, презентация, қолдану нұсқаулығы және демонстрация сценарийі дайындалады. Команда бейнежазбаны сценарий бойынша түсіреді."
    if DATA:
        outcome = "Жұмыс істейтін веб-қосымша, қайта оқытылатын модель, жасанды CSV жиыны, презентация, қолдану нұсқаулығы және бейне сценарийі дайын. Команда бейнежазбаны сценарий бойынша түсіреді."
        outcome += f" Жасанды тест жиынында accuracy {DATA['accuracy']:.3f}, macro-F1 {DATA['macro_f1']:.3f}. Нақты өтініштердегі сапа өзгеше болуы мүмкін."
    part(12, outcome)

    doc.add_page_break()
    part(13,
         "Кафедра қазақша және орысша мәтінмен жұмыс істейтін модельді, топтық бөлу әдісін және жергілікті веб-қосымшаны оқу мысалы ретінде қолдана алады. Қала тұрғыны үшін ұсынылған бағыт пен мәртебе түсінікті болады, ал қызмет басшысы санат пен аудан жүктемесін көре алады.",
         "Есепке тәулігіне 100 өтініш алынды. Қолмен алғашқы сұрыптау әр өтінішке 3 минут, автоматты санатты шолу 1 минут, қолмен тексеру 3 минут деп болжанды.",
         (f"Жасанды тестте автоматты санат {DATA['test'] - DATA['review_count']}/{DATA['test']} өтінішке берілді. Осы үлесті қолдансақ, қолмен 300 минут, жүйемен {kz_number(WITH_TOOL)} минут шығады. Айырма {kz_number(SAVED)} минут немесе {kz_number(SAVED / 3)}%. Бұл пилотта өлшенген нәтиже емес." if DATA else f"Шартты 80% автоматты сұрыптауда айырма {kz_number(SAVED)} минут болады."),
         (f"Жасанды тестте {DATA['review_count']} өтініш {DATA['test']} мысалдың ішінен сенім шегінен төмен түсті. Нақты оператор жүктемесін пилотта бөлек өлшеу керек." if DATA else "Операторға түсетін өтініштердің үлесін бөлек бағалау жоспарланған."),
         "Университетте инфрақұрылымға қатысты өтініштерді сұрыптауға бейімдеуге болады. Ол үшін рұқсаттар, қызметтер тізімі және қайта бағалауға арналған деректер қажет.")
    part(14)
    add_table(doc, ("Қиындық", "Шешім"), RISKS)
    part(15)
    for row in DEMO:
        doc.add_paragraph(row, "List Number")
    doc.save(DOCS / "jospar.docx")


def color(value):
    return RGBColor.from_string(value)


def box(slide, x, y, w, h, content, size=20, bold=False, tint=INK, align=PP_ALIGN.LEFT):
    text_box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = text_box.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Inches(0)
    frame.margin_top = frame.margin_bottom = Inches(0)
    for i, line in enumerate(content.split("\n")):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.text = line
        paragraph.alignment = align
        paragraph.font.name = FONT
        paragraph.font.size = Pt(size)
        paragraph.font.bold = bold
        paragraph.font.color.rgb = color(tint)
        paragraph.space_after = Pt(0)
    return text_box


def rect(slide, x, y, w, h, tint=SOFT):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color(tint)
    shape.line.fill.background()


# Colour and composition adapted from the supplied Blue and Green PDF.
SLIDE_NAVY = "071E59"
SLIDE_BLUE = "007AF2"
SLIDE_GREEN = "94CE30"
SLIDE_BORDER = "AFCFFC"
SLIDE_SOFT = "F2F7FF"
SLIDE_NOTE = "365078"
SLIDE_ASSETS = DOCS / "assets"
SLIDE_TITLE = "Қала тұрғындарының өтініштерін\nталдайтын интеллектуалды жүйе"


def shape(slide, kind, x, y, w, h, fill, stroke=None, rounding=None):
    item = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    item.fill.solid()
    item.fill.fore_color.rgb = color(fill)
    if stroke:
        item.line.color.rgb = color(stroke)
        item.line.width = Pt(.9)
    else:
        item.line.fill.background()
    if rounding is not None:
        item.adjustments[0] = rounding
    return item


def card(slide, x, y, w, h, fill=WHITE, stroke=SLIDE_BORDER):
    return shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, stroke, .13)


def spot(slide, x, y, diameter=.4):
    shape(slide, MSO_SHAPE.OVAL, x, y, diameter, diameter, SLIDE_GREEN)


def label(slide, x, y, w, h, content, size=19, bold=False, tint=SLIDE_NAVY, align=PP_ALIGN.LEFT):
    return box(slide, x, y, w, h, content, size, bold, tint, align)


def organic_photo(slide, path, x, y, w, h):
    if not path.exists():
        return False
    width, height = round(w * 155), round(h * 155)
    with Image.open(path) as original:
        photo = ImageOps.fit(original.convert("RGB"), (width, height), centering=(.5, .53))
    mask = Image.new("L", (width, height))
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=round(height * .13), fill=255)
    draw.polygon([(width, height - round(height * .25)),
                  (width, height), (width - round(height * .25), height)], fill=0)
    photo.putalpha(mask)
    buffer = BytesIO()
    photo.save(buffer, format="PNG")
    buffer.seek(0)
    slide.shapes.add_picture(buffer, Inches(x), Inches(y), width=Inches(w), height=Inches(h))
    return True


def preview(slide, name, x, y, w, h):
    path = screenshot_path(name)
    with Image.open(path) as original:
        # Remove outer page margins and the prototype footer for better projection.
        side = round(original.width * .105)
        image = original.crop((side, 0, original.width - side, original.height - 59)).convert("RGB")
        ratio = image.width / image.height
        buffer = BytesIO()
        image.save(buffer, format="PNG")
    buffer.seek(0)
    image_w = min(w - .12, (h - .12) * ratio)
    image_h = image_w / ratio
    card(slide, x, y, w, h, SLIDE_SOFT)
    slide.shapes.add_picture(buffer, Inches(x + (w - image_w) / 2), Inches(y + (h - image_h) / 2),
                             width=Inches(image_w), height=Inches(image_h))


def build_slides():
    deck = Presentation()
    deck.slide_width = Inches(13.3333)
    deck.slide_height = Inches(7.5)
    deck.core_properties.title = TITLE
    deck.core_properties.author = ", ".join(TEAM)
    skyline = SLIDE_ASSETS / "almaty-skyline.jpg"

    def page(header=None):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = color(SLIDE_NAVY)
        shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, .21, .21, 12.91, 7.08, WHITE, rounding=.046)
        if header:
            label(slide, .62, .47, 8.2, .23, "ALT университеті  /  Smart City", 11, True, SLIDE_BLUE)
            label(slide, .62, .88, 12.05, .72, header, 35, True, SLIDE_BLUE)
            spot(slide, 12.03, .56, .39)
        label(slide, 11.92, 6.94, .62, .22, f"{len(deck.slides)} / 7", 10, False, SLIDE_NOTE, PP_ALIGN.RIGHT)
        return slide

    def panel(slide, x, y, w, h, heading, content, body_size=17):
        card(slide, x, y, w, h)
        label(slide, x + .2, y + .19, w - .4, .36, heading, 19, True)
        label(slide, x + .2, y + .68, w - .4, h - .78, content, body_size)

    slide = page()
    shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 5.1, .24, 3.13, .55, SLIDE_BLUE, rounding=.18)
    label(slide, 5.2, .41, 2.93, .23, "ALT университеті", 12, True, WHITE, PP_ALIGN.CENTER)
    label(slide, .7, .99, 11.93, 1, "smart city", 64, True, SLIDE_BLUE, PP_ALIGN.CENTER)
    label(slide, .83, 2.15, 11.68, 1.10, SLIDE_TITLE, 25, True, SLIDE_NAVY, PP_ALIGN.CENTER)
    cover_photo = organic_photo(slide, skyline, 3.98, 3.39, 5.39, 2.74)
    if not cover_photo:
        preview(slide, "operator", 4.50, 3.32, 4.34, 2.82)
    label(slide, .75, 3.73, 3.05, .41, "Орындағандар", 17, True)
    label(slide, .75, 4.20, 2.99, 1.67, "\n".join(TEAM), 16)
    label(slide, 9.61, 3.73, 2.89, .41, "Оқытушы", 17, True)
    label(slide, 9.61, 4.20, 2.87, 1.43,
          f"{TEACHER}\nТоп · [Топты енгізіңіз]\n[Қорғау күні]", 15)
    spot(slide, 9.12, 5.81, .36)
    label(slide, .76, 6.58, 5.80, .34, "«Жасанды интеллект» пәні  •  Алматы, 2026", 14, False, SLIDE_NOTE)
    if cover_photo:
        slide.notes_slide.notes_text_frame.text = (
            "Алматы, Көктөбе көрінісі. Фото: Dauren Nabijan, Wikimedia Commons, CC0 1.0. "
            "Кадр қиылды. https://commons.wikimedia.org/wiki/File:Almaty_Skyline.jpg"
        )

    slide = page("Мәселе және мақсат")
    panel(slide, .69, 1.81, 4.04, 2.04, "Мәселе",
          "Қолмен сұрыптау уақыт алады. Қате бағытталған өтініш қайта қаралады.", 18)
    panel(slide, 4.92, 1.81, 4.04, 2.04, "Мақсат",
          "Санат пен басымдықты анықтап, жауапты қызметті ұсыну.", 18)
    card(slide, 9.16, 1.83, 3.37, 2.02, SLIDE_SOFT)
    label(slide, 9.39, 2.19, 2.89, 1.23, "Жол · қоқыс\nЖарық · су · жылу", 18, True)
    label(slide, .71, 4.23, 11.87, .43, "Жүйені кім қолданады?", 22, True, SLIDE_BLUE)
    for i, (title, body) in enumerate([
        ("Қала тұрғыны", "Өтініш беріп, мәртебесін бақылайды."),
        ("Оператор", "Кезекті қарап, санат пен мәртебені түзетеді."),
        ("Қызмет басшысы", "Аудандар бойынша жүктемені қарайды."),
    ]):
        panel(slide, .69 + 4.0 * i, 4.88, 3.84, 1.72, title, body, 16)

    slide = page("ЖИ, деректер және қорғау")
    for i, (title, body) in enumerate([
        ("Кіріс", "Қазақша және орысша өтініш"),
        ("Жіктеу", "Символдық TF-IDF және логистикалық регрессия"),
        ("Ұсыныс", "Санат, басымдық, қызмет және келесі әрекет"),
    ]):
        panel(slide, .69 + i * 4.0, 1.78, 3.84, 1.89, title, body, 17)
    card(slide, .69, 3.97, 5.67, 2.46, SLIDE_SOFT)
    label(slide, .91, 4.17, 5.23, .62, f"{DATA['total'] if DATA else 720} жасанды мәтін", 27, True, SLIDE_BLUE)
    split = f"Оқыту · {DATA['train']}     Тест · {DATA['test']}" if DATA else "Үлгі топтары бөлек бөлінеді"
    label(slide, .91, 4.90, 5.24, .41, split, 18, True)
    label(slide, .91, 5.44, 5.24, .76, "0,62-ден төмен сенім → қолмен тексеру", 16)
    panel(slide, 6.55, 3.97, 5.98, 2.46, "Деректерді қорғау",
          "Аты-жөні мен телефон сұралмайды.\nМәртебе бақылау кодымен ашылады.\nФотоға келісім және API кілті қажет.", 16)

    slide = page("Қызметтер және технологиялар")
    card(slide, .69, 1.81, 11.86, 4.80)
    shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, .91, 2.02, 11.42, .58, SLIDE_BLUE, rounding=.18)
    label(slide, 1.12, 2.14, 5.90, .37, "Қосымшаның қызметі", 18, True, WHITE)
    label(slide, 7.19, 2.14, 4.91, .37, "Технология", 18, True, WHITE)
    for i, (left, right) in enumerate([
        ("Өтініш беру, түбіртек және мәртебе", "HTML, CSS, JavaScript"),
        ("Санат, басымдық және бағыт ұсыну", "Python, Pandas, Scikit-learn"),
        ("Өтініш пен тарихты сақтау", "FastAPI, Uvicorn, SQLite"),
        ("Диаграмма, сүзгі және CSV есебі", "Plotly, JavaScript"),
        ("Фотоға қосымша сипаттама беру", "Gemini API немесе OpenAI API"),
    ]):
        y = 2.74 + i * .69
        if i % 2 == 0:
            rect(slide, .92, y - .05, 11.39, .60, SLIDE_SOFT)
        label(slide, 1.12, y + .035, 5.93, .47, left, 17, True)
        label(slide, 7.19, y + .035, 4.92, .47, right, 17)

    slide = page("Өтініштен мәртебеге дейін")
    for i, (name, title, summary) in enumerate([
        ("submit", "1. Өтініш беру", "Аудан, орын, сипаттама"),
        ("result", "2. Нәтижені оқу", "Санат, басымдық, қызмет"),
        ("operator", "3. Мәртебені жаңарту", "Іздеу, сүзгі және сақтау"),
    ]):
        x = .69 + i * 4.0
        label(slide, x, 1.79, 3.86, .40, title, 19, True)
        preview(slide, name, x, 2.28, 3.85, 3.44)
        label(slide, x, 5.88, 3.86, .43, summary, 16)
    spot(slide, .72, 6.48, .27)
    label(slide, 1.13, 6.45, 11.16, .43, "Бақылау кодымен мәртебені тексереміз. Көрсетілімдегі деректер жасанды.", 15)

    slide = page("Жұмыс кезеңдері мен міндеттер")
    for i, (week, content) in enumerate([
        ("1-апта", "Талаптар және деректер"),
        ("2-апта", "Модель, интерфейс және API"),
        ("3-апта", "Сынақ және қорғау"),
    ]):
        x = .69 + i * 4
        card(slide, x, 1.80, 3.84, 1.40, SLIDE_SOFT)
        label(slide, x + .19, 2.00, 3.46, .40, week, 22, True, SLIDE_BLUE)
        label(slide, x + .19, 2.50, 3.46, .52, content, 16)
    card(slide, .69, 3.54, 11.85, 3.06)
    for i, (name, role, _) in enumerate(ROLES):
        y = 3.72 + i * .67
        spot(slide, .94, y + .055, .15)
        label(slide, 1.23, y, 4.1, .4, name, 19, True)
        label(slide, 5.35, y, 6.89, .48, role, 17)
        if i < 3:
            rect(slide, .98, y + .53, 11.29, .013, SLIDE_BORDER)

    slide = page("Нәтиже, пайда және қиындықтар")
    card(slide, .69, 1.79, 11.86, 1.25, SLIDE_BLUE, None)
    result = f"Accuracy {DATA['accuracy']:.3f}   •   Macro-F1 {DATA['macro_f1']:.3f}" if DATA else "Жіктеу сапасын бағалау"
    label(slide, .93, 1.98, 11.37, .55, result, 26, True, WHITE)
    scope = f"Жасанды тест: {DATA['accepted_count']} / {DATA['test']} автоматты, {DATA['review_count']} / {DATA['test']} қолмен тексеру." if DATA else "Жасанды тест жиыны."
    label(slide, .93, 2.56, 11.37, .30, scope, 15, False, WHITE)
    panel(slide, .69, 3.32, 5.68, 2.89, "Кафедра мен қалаға",
          f"Веб-прототип пен CSV жиыны\nКафедраға екі тілдегі оқу кейсі\n100 өтінішке {kz_number(SAVED)} минут үнем\nЕсептік болжам", 17)
    panel(slide, 6.56, 3.32, 5.98, 2.89, "Қиындықтар және шешімдер",
          "Дерек аз → үлгіні кеңейту\nСенім төмен → оператор тексереді\nИнтернет жоқ → жергілікті жұмыс\nЖеке деректер → жинауды шектеу\nТіл ерекшелігі → символдық модель", 16)
    spot(slide, .73, 6.56, .26)
    label(slide, 1.14, 6.51, 10.64, .44, "Нақты қалалық өтініштерде нәтиже өзгеше болуы мүмкін.", 15)
    deck.save(DOCS / "presentation.pptx")


if __name__ == "__main__":
    build_plan()
    build_slides()
