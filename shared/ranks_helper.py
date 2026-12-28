import re

from shared.string_helper import convert_full_to_half
from shared.constants import (
    RANK_NAMES,
    RANK_ABBREVIATION_MAP,
    KYU_LABELS,
    KYU_ENTRY_RANK
)

def find_entry_rank(text: str) -> str | None:
    """找出文字中的入口；級先原樣回傳標記，由 merge_kyu_into_entry 統一處理。認不得時回傳 None"""
    text = text.strip()
    if text in RANK_ABBREVIATION_MAP:
        return RANK_ABBREVIATION_MAP[text]

    for rank in RANK_NAMES:
        if rank in text:
            return rank

    if any(label in text for label in KYU_LABELS):
        return KYU_LABELS[0]

    return None

def expand_rank_range(start_text: str, end_text: str) -> list | None:
    """展開入口範圍，中間不插入級。任一端認不得或順序顛倒時回傳 None，不猜測"""
    kyu = KYU_LABELS[0]
    start = find_entry_rank(start_text) if start_text.strip() else RANK_NAMES[0]
    end = find_entry_rank(end_text)
    if start is None or end is None:
        return None

    # 級與無指定是同一個入口，位置相同
    start_idx = RANK_NAMES.index(KYU_ENTRY_RANK if start == kyu else start)
    end_idx = RANK_NAMES.index(KYU_ENTRY_RANK if end == kyu else end)
    if start_idx > end_idx:
        return None
    if end == kyu:
        return [start, end]

    return [start] + RANK_NAMES[start_idx + 1 : end_idx + 1]

def merge_kyu_into_entry(ranks: list) -> tuple[list, bool]:
    """
    級併入無指定入口，並去重、依標準順序排列。
    第二個回傳值為 True 時，代表原文只寫級、沒有寫無指定，入口是推論而來。
    """
    has_kyu = any(rank in KYU_LABELS for rank in ranks)
    is_inferred = has_kyu and KYU_ENTRY_RANK not in ranks
    entries = set(ranks) | ({KYU_ENTRY_RANK} if has_kyu else set())

    return [rank for rank in RANK_NAMES if rank in entries], is_inferred

def extract_ranks_by_regexs(ranks_str: str, regexs: list[str]) -> str:
    if not ranks_str or not regexs:
        return ranks_str

    ranks_str = convert_full_to_half(ranks_str)

    for pattern in regexs:
        if not pattern:
            continue
        match_res = re.search(pattern, ranks_str)
        if match_res:
            try:
                return match_res.group("ranks_text").strip()
            except IndexError:
                return match_res.group(1).strip()
    return ranks_str

def parse_peer_to_peer(ranks_str: str, unmatched: list) -> list:
    """第一份：點對點列舉型 (peer_to_peer)；認不得的文字加入 unmatched，由呼叫端警告"""
    ranks = []
    if not ranks_str:
        return ranks

    tokens = re.split(r"[・,、/]", ranks_str)
    for t in tokens:
        t = t.strip()
        if not t:
            continue

        norm_t = RANK_ABBREVIATION_MAP.get(t, t)

        if norm_t in RANK_NAMES or norm_t in KYU_LABELS:
            ranks.append(norm_t)
        else:
            unmatched.append(t)

    return ranks

def parse_range(ranks_str: str, unmatched: list) -> list:
    """第二份：範圍連續型 (range)；展開不了的範圍加入 unmatched，由呼叫端警告"""
    ranks = []
    if not ranks_str:
        return ranks
        
    range_symbol = '~'
    match_range = re.sub(r'[~～〜\-]', range_symbol, ranks_str)
    
    if range_symbol in match_range:
        start_part, end_part = match_range.split(range_symbol, 1)
        expanded = expand_rank_range(start_part, end_part)

        if expanded is None:
            unmatched.append(ranks_str)
        else:
            ranks.extend(expanded)
    else:
        unmatched.append(ranks_str)

    return ranks

def parse_hybrid(ranks_str: str, unmatched: list) -> list:
    """第三份（新功能）：混合型 (hybrid)
    例如："無指定・初段～四段" 或 "初段-参段・五段"
    """
    ranks = []
    if not ranks_str:
        return ranks

    # 核心邏輯：先用列舉符號（・、逗號、斜線）切開
    tokens = re.split(r"[・,、/]", ranks_str)
    
    for token in tokens:
        token = token.strip()
        if not token:
            continue
            
        # 檢查該子片段是否包含範圍符號
        if re.search(r'[~～〜\-]', token):
            # 如果包含範圍符號，直接呼叫剛剛寫好的 parse_range 函式
            ranks.extend(parse_range(token, unmatched))
        else:
            # 如果是單一值，直接呼叫剛剛寫好的 parse_peer_to_peer 函式
            ranks.extend(parse_peer_to_peer(token, unmatched))
            
    return ranks

ENTRY_PATTERN = "|".join((*RANK_NAMES, *KYU_LABELS))

def parse_free_text(text: str, unmatched: list) -> list:
    """
    從儲存格或審查名稱解析入口，列舉、範圍、以下／まで／以上可以混寫。
    看起來是段級但認不得的片段加入 unmatched，由呼叫端警告。
    """
    ranks = []
    text = re.sub(r"\s*[~～〜]\s*", "~", text)

    for token in re.split(r"[・,、/\s]|と", text):
        if token in RANK_ABBREVIATION_MAP:
            ranks.append(RANK_ABBREVIATION_MAP[token])
            continue

        found = re.findall(ENTRY_PATTERN, token)
        if not found:
            if re.search(r"[段級]", token):
                unmatched.append(token)
            continue

        expanded = found
        if "~" in token:
            expanded = expand_rank_range(*token.split("~", 1))
        elif re.search(r"以下|まで|迄", token):
            expanded = expand_rank_range("", found[-1])
        elif "以上" in token:
            expanded = expand_rank_range(found[0], RANK_NAMES[-1])

        if expanded is None:
            unmatched.append(token)
        else:
            ranks.extend(expanded)

    return ranks

def format_parsed_ranks(rank_list: list, rank_names) -> str:
    """第四份：在這裡才轉成 set 做去重，並依照標準順序排序輸出"""
    if not rank_list:
        return ""
        
    # 完成自動去重
    unique_ranks = set(rank_list)

    # 依照標準 RANK_NAMES 的順序進行過濾與排序
    sorted_output = [r for r in rank_names if r in unique_ranks]
    parsed_ranks_str = " | ".join(sorted_output)

    return parsed_ranks_str