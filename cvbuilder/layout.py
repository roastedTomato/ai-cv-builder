"""Bounded presentation settings; deliberately does not validate resume facts."""
from __future__ import annotations
import copy
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / 'web/static/resume-layout.json').read_text())
MODULES = ('summary', 'education', 'work', 'projects', 'skills', 'certificates')
MAX_SNAPSHOT_BYTES = 512 * 1024


def default_layout():
    return {'schema_version': 1, 'layout': 'single', 'global_style': copy.deepcopy(SCHEMA['global_style']),
            'columns': copy.deepcopy(SCHEMA['columns']), 'blocks': {k: {'visible': True, 'column': 'left' if k in ('skills', 'certificates') else 'right', 'style': {}} for k in MODULES}}


def _object(value, keys):
    if not isinstance(value, dict) or set(value) - set(keys):
        raise ValueError('外观设置包含无效字段。')


def _style(value, allowed):
    _object(value, allowed)
    enums = {'font': ('sans', 'serif'), 'title_numbering': ('none', 'decimal', 'chinese'), 'line': ('none', 'solid', 'dashed'), 'bullet': ('none', 'disc', 'decimal')}
    for key, item in value.items():
        if key in SCHEMA['limits']:
            low, high = SCHEMA['limits'][key]
            if isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item) or not low <= item <= high:
                raise ValueError('排版数值超出允许范围。')
        elif key in enums:
            if item not in enums[key]: raise ValueError('请选择有效的排版选项。')
        elif key == 'title_bold':
            if not isinstance(item, bool): raise ValueError('标题加粗设置无效。')
        elif not isinstance(item, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', item):
            raise ValueError('颜色必须是六位 HEX 色值。')


def normalize_layout(settings):
    if not isinstance(settings, dict): raise ValueError('外观设置无效。')
    result = default_layout()
    if 'schema_version' not in settings:
        _object(settings, ('template_id', 'color', 'page_width'))
        # Historical presentation faults recover to defaults without dropping content.
        color = settings.get('color')
        if isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color):
            result['global_style']['accent_color'] = color
        result['layout'] = 'double' if settings.get('template_id') == 'template-06' else 'single'
        return result
    _object(settings, ('schema_version','layout','global_style','columns','blocks'))
    if type(settings['schema_version']) is not int or settings['schema_version'] != 1 or settings.get('layout') not in ('single','double'):
        raise ValueError('布局版本或类型无效。')
    global_style = settings.get('global_style', {})
    _style(global_style, SCHEMA['global_style'])
    columns = settings.get('columns', {})
    _object(columns, SCHEMA['columns'])
    if 'ratio' in columns and (type(columns['ratio']) is not int or columns['ratio'] not in (30,40,50)):
        raise ValueError('栏宽比例无效。')
    _style({k:v for k,v in columns.items() if k != 'ratio'}, ('gap','left_background','right_background'))
    blocks = settings.get('blocks', {})
    _object(blocks, MODULES)
    for key, block in blocks.items():
        _object(block, ('visible','column','style'))
        if 'visible' in block and not isinstance(block['visible'], bool): raise ValueError('区块显示设置无效。')
        if block.get('column', 'right') not in ('left','right'): raise ValueError('区块栏归属无效。')
        _style(block.get('style', {}), (*SCHEMA['block_style'], 'font','font_size','text_color','background','title_color'))
        result['blocks'][key].update(copy.deepcopy(block))
    result['layout'] = settings['layout']
    result['global_style'].update(global_style)
    result['columns'].update(columns)
    return result


def snapshot(content, order, settings):
    if not isinstance(content, dict) or not isinstance(order, list) or not all(isinstance(k,str) and k in MODULES for k in order) or len(set(order)) != len(order):
        raise ValueError('简历内容或模块顺序无效。')
    def bounded(value, depth=0):
        if depth > 12: raise ValueError('简历内容层级过深。')
        if isinstance(value, dict):
            for k,v in value.items():
                if not isinstance(k,str): raise ValueError('简历字段无效。')
                bounded(v, depth+1)
        elif isinstance(value,list):
            if len(value)>1000: raise ValueError('简历条目过多。')
            for v in value: bounded(v,depth+1)
        elif value is not None and not isinstance(value,(str,int,float,bool)): raise ValueError('简历字段无效。')
    bounded(content)
    result = {'resume_content': copy.deepcopy(content), 'module_order': order + [k for k in MODULES if k not in order], 'visual_settings': normalize_layout(settings)}
    try:
        encoded = json.dumps(result, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, RecursionError, UnicodeError) as exc:
        raise ValueError('简历内容必须是有效 JSON。') from exc
    if len(encoded) > MAX_SNAPSHOT_BYTES: raise ValueError('简历内容过大，请缩减后导出。')
    return result
