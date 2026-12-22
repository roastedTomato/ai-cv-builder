"""Conservative local extraction of explicit resume fields."""
from __future__ import annotations

import re
from typing import Any

EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])")
PHONE_LABEL = re.compile(r"(?:手机号码|联系电话|手机|电话|Mobile|Phone|Tel)[ \t]*[:：]?[ \t]*(\+?\d[\d ()-]{5,20}\d)", re.I)
CHINA_MOBILE = re.compile(r"(?<!\d)(?:\+?86[ -]?)?1[3-9]\d{9}(?!\d)")
NZ_MOBILE = re.compile(r"(?<!\d)(?:\+64[ -]?|0)2\d(?:[ -]?\d){7,9}(?!\d)")
NAME_LABEL = re.compile(r"(?im)^[ \t]*(?:姓名|Name)[ \t]*[:：][ \t]*([^\n|｜,，;；]{2,40})")
SKILL_HEADING = re.compile(r"^(?:专业技能|技能清单|技能[ /／、]+技术栈|技能|技术栈|Technical Skills|Skills)[ \t]*[:：]?[ \t]*(.*)$", re.I)
OTHER_HEADING = re.compile(r"^(?:个人信息|教育经历|教育背景|工作经历|工作经验|项目经历|项目经验|证书|自我评价|求职意向|Personal|Education|Experience|Projects|Certificates)[ \t]*(?:[:：].*)?$", re.I)


EXPERIENCE_HEADINGS = {
    "工作经历": "work", "工作经验": "work", "教育经历": "education", "教育背景": "education",
}
MONTH = r"\d{4}[./年-]\d{1,2}月?"
DATE_RANGE = re.compile(rf"{MONTH}\s*[-–—~～至]\s*(?:{MONTH}|至今|今)")
DEGREE_WITH_SUBJECT = re.compile(r"([\u4e00-\u9fff]{2,24})(学士|硕士|博士)")
GENERIC_DEGREE_SUBJECTS = {
    "本科", "研究生", "荣誉", "名誉", "双学位", "文学", "理学", "工学", "农学", "医学",
    "法学", "哲学", "经济学", "教育学", "历史学", "管理学", "艺术学", "军事学",
}


def complete_explicit_experience_fields(draft: dict[str, Any], text: str) -> None:
    """Recover missing fields from unambiguous, delimited experience headers."""
    rows: dict[str, dict[str, list[str]]] = {"work": {}, "education": {}}
    section = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        heading = line.rstrip("：:").strip()
        if heading in EXPERIENCE_HEADINGS:
            section = EXPERIENCE_HEADINGS[heading]
        elif OTHER_HEADING.fullmatch(line) or SKILL_HEADING.fullmatch(line):
            section = None
        elif section:
            parts = [part.strip() for part in re.split(r"[|｜\t]", line)]
            if len(parts) == 3 and parts[0] and parts[1] and DATE_RANGE.fullmatch(parts[2]):
                rows[section].setdefault(parts[0], []).append(parts[1])

    for item in draft.get("work", []):
        candidates = rows["work"].get(item.get("employer", "").strip(), [])
        if not item.get("title", "").strip() and len(candidates) == 1:
            item["title"] = candidates[0]

    for item in draft.get("education", []):
        candidates = rows["education"].get(item.get("school", "").strip(), [])
        if len(candidates) != 1 or item.get("major", "").strip():
            continue
        combined = candidates[0]
        degree = item.get("degree", "").strip()
        match = DEGREE_WITH_SUBJECT.fullmatch(combined)
        if match and degree in ("", combined, match[2]) and match[1] not in GENERIC_DEGREE_SUBJECTS:
            if not any(word in match[1] for word in ("荣誉", "名誉", "学位")):
                item["major"], item["degree"] = match.groups()


def extract_personal(text: str) -> dict[str, str]:
    result = {"name": "", "email": "", "phone": "", "location": ""}
    email = EMAIL.search(text)
    if email:
        result["email"] = email.group()
    for pattern in (PHONE_LABEL, CHINA_MOBILE, NZ_MOBILE):
        for match in pattern.finditer(text):
            value = match.group(1) if pattern is PHONE_LABEL else match.group()
            if 7 <= len(re.sub(r"\D", "", value)) <= 15:
                result["phone"] = value.strip()
                break
        if result["phone"]:
            break
    labeled = NAME_LABEL.search(text)
    if labeled:
        candidate = labeled.group(1).strip()
        if re.fullmatch(r"[\u4e00-\u9fff·]{2,6}|[A-Za-z][A-Za-z .'-]{1,39}", candidate):
            result["name"] = candidate
    if not result["name"]:
        for line in text.splitlines()[:6]:
            candidate = line.strip()
            if re.fullmatch(r"[\u4e00-\u9fff·]{2,4}", candidate) and not any(word in candidate for word in ("简历", "信息", "教育", "工作", "项目", "技能", "证书")):
                result["name"] = candidate
                break
    return result


def redact_personal(text: str, personal: dict[str, str]) -> str:
    text = EMAIL.sub("[邮箱已在本机提取]", text)
    for key in ("phone", "name"):
        value = personal.get(key, "")
        if value:
            text = text.replace(value, f"[{key}已在本机提取]")
    return text


def explicit_skill_names(text: str) -> set[str]:
    lines = text.splitlines()
    content: list[str] = []
    in_section = False
    for line in lines:
        line = line.strip()
        heading = SKILL_HEADING.fullmatch(line)
        if heading:
            in_section = True
            if heading.group(1):
                content.append(heading.group(1))
            continue
        if in_section and OTHER_HEADING.fullmatch(line):
            in_section = False
        if in_section and line:
            content.append(line)
    names = set()
    for line in content:
        for part in re.split(r"[、，,；;|｜\t]+|\s+[/／]\s+", line):
            part = re.sub(r"^\s*(?:[•·*\-]\s*|\d+[.、)）]\s+)", "", part).strip()
            part = re.split(r"[：:]", part, maxsplit=1)[0].strip()
            part = re.sub(r"[（(](?:熟练|精通|了解|掌握|基础)[^）)]*[）)]$", "", part).strip()
            if part:
                names.add(part.casefold())
    return names


def keep_explicit_skills(draft: dict[str, Any], text: str) -> dict[str, Any]:
    allowed = explicit_skill_names(text)
    seen: set[str] = set()
    retained = []
    for item in draft.get("skills", []):
        name = str(item.get("name", "")).strip()
        key = name.casefold()
        if key in allowed and key not in seen:
            item["name"] = name
            retained.append(item)
            seen.add(key)
    draft["skills"] = retained
    return draft
