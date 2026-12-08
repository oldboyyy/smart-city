"""Shared labels and triage rules used by the local prototype."""
import re

CATEGORIES = {
    "road": ("Жол жабыны", "Жолдарды күтіп ұстау қызметі", "Жол учаскесін қарап, жөндеу кезегін белгілеу."),
    "waste": ("Қоқыс", "Санитарлық тазалық қызметі", "Орнын тексеріп, қоқысты әкетуді жоспарлау."),
    "lighting": ("Жарық", "Көше жарығын күтіп ұстау қызметі", "Шам мен қорек желісін тексеру."),
    "water": ("Сумен қамту", "Сумен жабдықтау қызметі", "Су желісі мен қысымды тексеру."),
    "heating": ("Жылумен қамту", "Жылумен жабдықтау қызметі", "Жылу торабын және температураны тексеру."),
}
DISTRICTS = ("Алатау", "Алмалы", "Әуезов", "Бостандық", "Жетісу", "Медеу", "Наурызбай", "Түрксіб")
STATUSES = {"new": "Жаңа", "review": "Қолмен тексеріледі", "active": "Қаралуда", "resolved": "Орындалды"}
PRIORITIES = {"high": "Жоғары", "medium": "Орташа", "low": "Төмен"}
CONFIDENCE_THRESHOLD = 0.62
NEGATED_DANGER = re.compile(
    r"қауіп\s+(?:жоқ|туғызбайды)|қауіпті\s+емес|без\s+опасности|опасност\w*\s+нет|не\s+опасн\w*",
    re.IGNORECASE,
)
SAFETY = re.compile(
    r"терең\s+шұңқыр|адамға\s+қауіп|ашық\s+сым|"
    r"глубок\w*\s+ям|опасн\w*|огол[её]н\w*",
    re.IGNORECASE,
)
OUTAGE = re.compile(
    r"құбыр\w*\s+жарыл|су\s+бас|жылу\s+сөн|"
    r"(?:су|жылу)\s+(?:(?:мүлдем|мүлде)\s+)?(?:жоқ|тоқта\w*|өш\w*)|"
    r"(?:мүлдем|мүлде)\s+(?:су|жылу)\s+жоқ|"
    r"прорв\w*|затоп\w*|нет\s+(?:воды|отопления)|отопление\s+отключ",
    re.IGNORECASE,
)
LOW = re.compile(r"ыңғайлы\s+кезде|алдын\s+ала|планов|не\s+срочно", re.IGNORECASE)
PRIORITY_REASONS = {
    "safety": "Мәтінде қауіп белгісі бар.",
    "outage": "Мәтінде қызметтің тоқтауы немесе апат белгісі бар.",
    "routine": "Мәтінде жоспарлы немесе шұғыл емес жұмыс көрсетілген.",
    "standard": "Мәтінде шұғылдықтың айқын белгісі жоқ.",
    "operator": "Басымдықты оператор растады немесе өзгертті.",
}


def priority_decision(text: str) -> tuple[str, str]:
    if SAFETY.search(NEGATED_DANGER.sub("", text)):
        return "high", "safety"
    if OUTAGE.search(text):
        return "high", "outage"
    if LOW.search(text):
        return "low", "routine"
    return "medium", "standard"


def priority(text: str) -> str:
    return priority_decision(text)[0]
