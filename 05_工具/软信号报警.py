# -*- coding: utf-8 -*-
"""《铜簪》软信号报警（v3.1，2027-01-02）

只输出、不判阻断、不设配额。供审稿人判断，对应 06_写作规则.md 第十三节 7。
用法（仓库根目录或任意目录）：
    python 05_工具/软信号报警.py
    python 05_工具/软信号报警.py 019 020 031
输出：
    1. 场首环境句比例：逐章 环境起句场次／总场次，并列出各场首句；
    2. 高频动作、停顿词逐章计数：攥、按了按、掖、被角、手炉、过了一会儿、好一会儿、半天、半晌；
    3. 王喜报信章标记（段落含“王喜”且含报信类词）；
    4. 见深回宫整段口述标记（引号内 80 字以上且含朝政词）；
    5. 8-gram 非白名单报警（口径同 08_8字重复白名单.md：8-gram 与白名单短语有 7 字连续重合即白名单命中）。
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BODY_DIR = os.path.join(ROOT, '03_正文')

# 环境起句判定（2027-01-02 修订）：看句法角色，不只看词。
# 环境词作主语或独立环境分句（“檐下的冰凌子化了大半”“窗纸刚透白”）才算环境；
# 作宾语／伴随状态（扫雪、沾着雪粒、凑到炭盆边、袍角带热气）算动作。
TIME_CLAUSE_RE = re.compile(
    r'^(?:[天景成正宣洪永乾][顺泰化德统熙乐武隆]?[一二三四五六七八九十元]*年.*|'
    r'第[一二三四五六七八九十]+日|次[日早]|这年|那年|年过了|开春以后|进了[一二三四五六七八九十]+月|'
    r'[一二三四五六七八九十]+月(?:里|末|中|初)?|腊月(?:里|末|廿[一二三四五六七八九十]+)?|正月(?:里|末|初[一二三四五六七八九十]+)?|'
    r'[春夏秋冬](?:天|日|季|月)?|午[后前]|傍晚|夜里|入夜|次日|这天|那日|此时|天快亮时|天还没亮时|天将亮时|天一亮|'
    r'天(?:还没亮|不亮|快亮|将亮|刚亮|一亮)[^，。；！？]*|'
    r'.{0,6}第[一二三四五六七八九十]+日|.{0,4}那日)$'
)
PERSON_RE = re.compile(
    r'^(?:贞儿|见深|王喜|汪直|周氏|奶娘|太后|周太后|皇后|吴皇后|王氏|阁老|兵部|户部|礼部|司礼监|六科|'
    r'赵辅|李秉|陆给事中|钱内官|孙公公|郑姑姑|赵典衣|阿沅|陈宫人|何内官|赵内官|福安|小内侍|内侍|'
    r'众人|殿中|院里的人|孩子|他|她|我|你|这|那|一|两|几|众|有)'
)
# 环境词作主语：可带“……的”限定语，或以“一场／一阵”等量词起头
ENV_SUBJ_RE = re.compile(
    r'^(?:[^，。；！？]{0,6}的)?(?:窗纸|日头|太阳|月光|雪|雨|雨水|风|灯芯?|烛|檐下|檐上|冰凌|日影|影子|'
    r'潮气|水汽|烟|树叶|暑气|炭盆|夜色|光|药味|香气|火苗|炉火|'
    r'杏花|桃花|柳枝|柳条|枝头|草(?=绿|黄|枯|长)|花(?=开|落|谢)|'
    r'天(?=放晴|黑|短|亮|还没亮|快亮|色|气|变了))'
    r'|^(?:[^，。；！？]{0,5}(?:年|月|日|末|里|初)|傍晚|夜里|午后|清晨|入夜|午[后前])?(?:又)?(?:落了|下了|起了|刮了|落|下|起|刮)?(?:头|第[一二三])?(?:一场|一阵|一层|几场)?(?:雨|雪|风)(?:下|落|停|起|压|吹|飘|打|透)?'
    r'|^(?:偏殿|殿里|屋里|院里|廊下).{0,5}(?:闷|冷|热|暗|亮|潮)'
    r'|^夜里.{0,3}(?:闷|冷|热|静)'
    r'|^檐下.{0,4}(?:冰凌|滴水|水)'
)
# 人工标注覆盖表：{(章号, 场序号1起): '环境'|'动作'|'对白'|'时间直陈'}；脚本优先采用
OVERRIDES = {}
TIME_RE = TIME_CLAUSE_RE
WORDS = ['攥', '按了按', '掖', '被角', '手炉', '过了一会儿', '好一会儿', '半天', '半晌']
WL_PHRASES = [
    '说宫里的房子有一千间',
    '到了宫里想娘了就摸摸它摸摸就暖和了',
    '记住人的名字往后进了宫人家叫得上名字的',
    '长大了给你买个大院子冬天烧好多炭',
    '等的时候别出声别让人瞧出来',
    '心里知道就好别说出来',
    '我要立你当皇后',
    '你伺候他这些年我没亏待过你',
    '你伺候皇帝这些年',
    '本朝没有这个例',
    '于少保是好人么',
    '抢了两个屯堡掠了人畜',
    '陈循领头上了表司礼监',
    '伸到孩子鼻子底下',
    '把手伸到孩子鼻子底下',
]
WL7 = set()
for _p in WL_PHRASES:
    for _i in range(len(_p) - 6):
        WL7.add(_p[_i:_i + 7])

HAN_RE = re.compile(r'[^\u4e00-\u9fff]')


def wl_hit(g):
    return any(g[i:i + 7] in WL7 for i in range(2))


def first_sentence(text):
    m = re.match(r'^([^。！？]*[。！？])', text)
    return (m.group(1) if m else text[:40]).strip()


def scene_type(first, cid=None, idx=None):
    if cid is not None and (cid, idx) in OVERRIDES:
        typ = OVERRIDES[(cid, idx)]
        return typ, typ == '环境'
    s = first_sentence(first)
    if s.startswith('“') or '：“' in s:
        return '对白', False
    clauses = [c.strip() for c in re.split(r'[，。；！？]', s) if c.strip()]
    for c in clauses:
        if TIME_CLAUSE_RE.match(c):
            continue
        # 句首时间分句先跳过；第一个非时间分句按句法角色裁定：
        # 环境词作主语（含“的”字限定语）即环境，其余（人物作主语、动作、状态）一律动作／细节
        if ENV_SUBJ_RE.match(c):
            return '环境', True
        return '动作／细节', False
    return '时间直陈', False


def main():
    want = set(a for a in sys.argv[1:] if a.isdigit())
    files = sorted(glob.glob(os.path.join(BODY_DIR, '*.md')))
    grams = {}
    rows = []
    for f in files:
        raw = open(f, 'rb').read().decode('utf-8')
        cid = re.search(r'(\d{3})_', os.path.basename(f)).group(1)
        if want and cid not in want:
            continue
        lines = raw.replace('\r\n', '\n').split('\n')
        title = lines[0][2:].strip()
        body = '\n'.join(lines[1:]).strip('\n')
        scenes = body.split('\n---\n')
        st = []
        env_n = 0
        for k, s in enumerate(scenes, 1):
            paras = [p.strip() for p in s.split('\n') if p.strip()]
            first = paras[0]
            typ, env = scene_type(first, cid, k)
            if env:
                env_n += 1
            st.append((typ, first_sentence(first)))
        cnt = {w: body.count(w) for w in WORDS}
        wx = []
        for i, para in enumerate(body.split('\n'), 1):
            if '王喜' in para and re.search('报|打听|回话|递话|消息|塘报|军报|告诉|说', para):
                wx.append((i, para[:36]))
        ks = []
        for i, para in enumerate(body.split('\n'), 1):
            for q in re.findall('“([^”]*)”', para):
                if len(q) >= 80 and re.search('朝|殿|阁|兵部|户部|粮|塘报|军报|议|监军|内帑|司礼监|旨意', q):
                    ks.append((i, q[:30]))
                    break
        clean = HAN_RE.sub('', body)
        grams[cid] = set(clean[i:i + 8] for i in range(len(clean) - 7))
        rows.append((cid, title, len(scenes), env_n, st, cnt, wx, ks))

    print('=== 一、场首环境句比例（软信号，不阻断）===')
    for cid, title, n, env_n, st, cnt, wx, ks in rows:
        print('%s %s：环境起句 %d/%d' % (cid, title, env_n, n))
        for k, (typ, fs) in enumerate(st, 1):
            print('   S%d [%s] %s' % (k, typ, fs))

    print('\n=== 二、高频动作、停顿词逐章计数 ===')
    print('章  ' + '  '.join(WORDS) + '  停顿合计')
    tot = {w: 0 for w in WORDS}
    for cid, title, n, env_n, st, cnt, wx, ks in rows:
        for w in WORDS:
            tot[w] += cnt[w]
        print('%s  %s  %d' % (cid, '  '.join(str(cnt[w]) for w in WORDS), sum(cnt[w] for w in WORDS[5:])))
    print('合计  ' + '  '.join('%s=%d' % (w, tot[w]) for w in WORDS) + '  停顿合计=%d' % sum(tot[w] for w in WORDS[5:]))

    print('\n=== 三、王喜报信章标记（疑似，人工判断）===')
    for cid, title, n, env_n, st, cnt, wx, ks in rows:
        if wx:
            print('%s %s：%d 处' % (cid, title, len(wx)))
            for ln, s in wx[:3]:
                print('   L%d %s' % (ln, s))

    print('\n=== 四、见深回宫整段口述标记（引号内≥80字且含朝政词）===')
    for cid, title, n, env_n, st, cnt, wx, ks in rows:
        if ks:
            print('%s %s：%d 处' % (cid, title, len(ks)))
            for ln, s in ks[:4]:
                print('   L%d %s…' % (ln, s))

    print('\n=== 五、8-gram 非白名单报警（口径同 08 白名单）===')
    ids = list(grams)
    pairs = 0
    total = 0
    wl = 0
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            h = grams[ids[i]] & grams[ids[j]]
            if not h:
                continue
            nw = [x for x in h if not wl_hit(x)]
            wl += len(h) - len(nw)
            if nw:
                pairs += 1
                total += len(nw)
                print('%s/%s %d 处：%s' % (ids[i], ids[j], len(nw), '；'.join(sorted(nw)[:4])))
    print('合计：非白名单 %d 处、%d 对章；白名单命中 %d 处（仅统计所选章之间）' % (total, pairs, wl))


if __name__ == '__main__':
    main()
