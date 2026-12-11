#!/usr/bin/env python3
"""공문서·공공기관 문장에서 형식 오류와 공공언어 표현 후보를 찾는다.

규칙(정규식)과 낱말 목록으로 찾을 수 있는 것만 본다. 문장 호응, 대체어 선택,
문맥 판단은 하지 않으므로 결과는 "후보"이고 최종 판단은 교정하는 사람이 한다.

사용법
  python check.py 파일.md                    # 문서 종류를 모를 때
  python check.py 파일.md --type 기안문      # 기안문 | 보도자료 | 공고문 | 안내문 | 보고서 | 기타
  python check.py - < 글.txt                 # 표준 입력
  python check.py 파일.md --json             # JSON 출력
  python check.py 파일.md --no-local         # references/local 낱말 목록을 쓰지 않음

출력 등급
  높음  거의 확실한 오류(규정·어문 규범 위반). 공식 명칭이 아니면 고친다.
        [인용문 안] 표시: 맞춤법·띄어쓰기·외래어 표기는 고치고(오류), 낱말 바꾸기는 확인 항목으로.
  확인  오류일 수 있는 후보. 문맥을 보고 판단한다.
  권장  규범에는 맞지만 더 쉬운 말·자연스러운 표현을 검토할 곳.
  통일  허용 표기가 한 문서 안에서 섞임.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

TYPES = ("기안문", "보도자료", "공고문", "안내문", "보고서", "법령문", "기타")
LOCAL_DIR = Path(__file__).resolve().parent.parent / "references" / "local"

RULE = "행정업무규정"  # 「행정업무의 운영 및 혁신에 관한 규정」
RULE_S = "행정업무규정 시행규칙"
LAW = "국어기본법 제14조①"

# ---------------------------------------------------------------------------
# 한글 도우미


def jong(ch: str) -> int:
    """한글 음절의 받침 번호(0이면 받침 없음, 4는 ㄴ). 한글이 아니면 -1."""
    code = ord(ch) - 0xAC00
    return code % 28 if 0 <= code < 11172 else -1


NIEUN = 4
H = "[가-힣]"
# 뒤에 조사가 붙거나 한글이 아닌 것이 오는 자리
PJ = r"(?=$|[^가-힣]|[을를이은는의에도과와만으로])"

# ---------------------------------------------------------------------------
# 낱말 목록

# 외래어 표기 오류(높음): 틀린 형태 → 바른 형태
LOANWORDS = {
    "워크샵": "워크숍", "컨텐츠": "콘텐츠", "메뉴얼": "매뉴얼", "센타": "센터", "리더쉽": "리더십",
    "메세지": "메시지", "포탈": "포털", "비지니스": "비즈니스", "데이타": "데이터", "디지탈": "디지털",
    "비젼": "비전", "팀웍": "팀워크", "스탠다드": "스탠더드", "라이센스": "라이선스", "심포지움": "심포지엄",
    "악세사리": "액세서리", "악세서리": "액세서리", "팜플렛": "팸플릿", "플랭카드": "플래카드", "카다로그": "카탈로그",
    "스케쥴": "스케줄", "캡쳐": "캡처", "인턴쉽": "인턴십", "텔레비젼": "텔레비전", "쥬스": "주스",
    "싱가폴": "싱가포르", "말레이지아": "말레이시아", "슬럿지": "슬러지", "레크레이션": "레크리에이션",
    "컨셉": "콘셉트", "앙케이트": "앙케트", "로보트": "로봇", "까페": "카페", "케잌": "케이크",
    "알콜": "알코올", "블럭": "블록", "스티로폴": "스티로폼", "스탭": "스태프(staff)", "아울렛": "아웃렛",
    "타겟": "타깃", "파이팅": "파이팅", "화이팅": "파이팅", "멘트": "멘트", "샵": "숍",
    "리플렛": "리플릿", "마켓팅": "마케팅", "쉘터": "셸터", "브라켓": "브래킷", "크레딧": "크레디트",
    "유니트": "유닛", "부페": "뷔페", "팡파레": "팡파르", "포르투칼": "포르투갈", "느와르": "누아르",
    "돈까스": "돈가스", "모짜르트": "모차르트", "싸인펜": "사인펜", "티켓팅": "티케팅",
}
LOANWORDS = {k: v for k, v in LOANWORDS.items() if k != v}

# 쉬운 말(권장): 대상 → 다듬은 말. 정규식 키는 ^로 시작한다.
PLAIN = {
    "금번": "이번", "금년": "올해", "금일": "오늘", "익일": "다음 날", "익월": "다음 달", "익년": "다음 해, 이듬해",
    "향후": "앞으로", "^상기(?=의|\\s|한 바)": "위의, 위에 적은", "^당해(?!\\s?연도)": "해당, 그, 그해(때를 가리키면)",
    "조속히": "빨리, 되도록 빨리", "^조속한": "빠른", "가급적": "될 수 있으면, 되도록", "제반": "여러, 모든",
    "감안": "고려", "사료됨": "생각함", "사료됩니다": "생각합니다", "사료되": "생각되",
    "^득하(?=[여고지기였])": "받-, 얻-", "^득한": "받은, 얻은", "송부": "보냄, 보내다", "수령": "받음, 받다",
    "수취인": "받는 사람", "요망": "바람, -하시기 바랍니다", "필히": "반드시", "제고": "높임, 높이다",
    "도출": "이끌어 냄", "^상이(?=한|하)": "다른, 다르다", "부합": "맞음, 들어맞다", "일환으로": "하나로",
    "소관": "담당, 맡은", "하절기": "여름철", "동절기": "겨울철", "별첨": "붙임", "의거": "따라",
    "^경과하(?=[였여고면는])": "지나-", "도과": "지남", "징구": "받음, 걷음", "해태": "게을리함",
    "강구": "마련", "^시정하": "바로잡-", "미연에": "미리", "소기의": "기대한", "시말서": "경위서",
    "견습": "수습", "구좌": "계좌", "거래선": "거래처", "불입": "납입", "가불": "선지급",
    "고수부지": "둔치", "노견": "갓길", "망년회": "송년회", "공란": "빈칸", "시건": "잠금",
    "굴삭기": "굴착기", "행선지": "목적지", "^일체(?=의|를|\\s?(?:비용|경비|서류))": "모든, 전부",
    "홈페이지": "누리집", "웹사이트": "누리집", "이메일": "전자 우편", "매뉴얼": "설명서, 안내서, 지침",
    "가이드라인": "지침", "로드맵": "단계별 이행안, 청사진", "^마스터\\s?플랜": "종합 계획, 기본 계획",
    "인프라": "기반, 기반 시설", "거버넌스": "민관 협력, 협치, 관리", "인센티브": "성과급, 혜택, 유인책",
    "모니터링": "점검, 감시", "프로세스": "과정, 절차", "이슈": "쟁점, 논점", "리스크": "위험",
    "니즈": "필요, 수요", "태스크포스": "전담 팀, 특별팀", "^컨트롤\\s?타워": "지휘 본부, 지휘부",
    "원스톱": "한자리, 일괄", "^투\\s?트랙": "두 갈래, 양면", "벤치마킹": "본따르기, 견주기",
    "피드백": "의견, 반응", "브레인스토밍": "생각 모으기, 자유 토론", "^워킹\\s?그룹": "실무단",
    "팝업": "알림창", "다운로드": "내려받기", "업로드": "올리기", "^체크\\s?리스트": "점검표",
    "부스": "홍보관, 전시관", "컨설팅": "상담, 자문", "클러스터": "연합 지구, 협력 지구",
    "플랫폼": "기반, 터전", "바우처": "이용권", "롤모델": "본보기", "패러다임": "틀, 체계",
    "시너지": "상승효과", "스크린도어": "안전문", "브로슈어": "안내서", "데모데이": "시연회",
    "킥오프": "첫 회의", "^테스트\\s?베드": "시험장, 시험대", "^라운드\\s?테이블": "원탁회의",
    "차폐": "가림", "수속": "절차", "^갈음(?=하|합|한|할|함)": "대신", "멸실": "없어짐", "컨펌": "확인",
    "^양질의": "질 좋은", "^토대(?=[로를가이는])": "바탕, 밑바탕", "^노면": "길바닥, 도로면", "나대지": "빈 땅",
    "비산먼지": "날림 먼지", "^서포터즈|^서포터스": "후원단, 응원단",
        "^마인드(?!맵)": "마음가짐", "^호선(?=하|한|할|함|으로)": "투표로 뽑음", "^계리": "회계 처리",
}

# 권위적 표현(권장)
AUTHORITY = {
    "통보": "알림", "^만전을\\s?기": "철저히 대비", "^철저를\\s?기": "철저히 하", "명심": "유의",
    "독려": "요청, 당부",     "하달": "전달", "^시달(?=하|되|함|된)": "전달", "치하": "(빼거나) 감사", "엄수": "지킴",
}

# 차별적 표현(권장)
DISCRIM = {
    "학부형": "학부모", "미망인": "고인의 배우자", "처녀작": "첫 작품", "처녀비행": "첫 비행",
    "처녀출전": "첫 출전", "여류": "(성별 표시 빼기)", "간호원": "간호사", "운전수": "운전기사",
    "청소부": "환경미화원", "정신박약": "지적 장애", "불구자": "장애인", "벙어리": "언어 장애인",
    "장님": "시각 장애인", "절름발이": "지체 장애인", "결손가정": "한부모 가족", "결손 가정": "한부모 가족",
    "혼혈아": "다문화 가정 자녀", "농아자": "청각·언어 장애인", "정신병자": "정신 질환자",
    "여의사": "의사", "여선생": "선생", "샐러리맨": "회사원, 직장인", "집사람": "배우자", "안사람": "배우자",
    "맘카페": "육아 카페", "노가다": "건설 노동자, 공사판 일", "^저희\\s?나라": "우리나라",
}

# 복합 명사: 일반 명사 두 개가 붙은 구(회의결과, 종합계획)를 찾는 데 쓰는 뒷말
COMPOUND_HEAD = set("""계획 결과 기관 업체 센터 기간 사항 강화 관리 확인 지원 절차 신청 문서 부서 대상 방법 내용 현황 회의
개선 운영 점검 추진 평가 교육 사업 제도 정책 시설 자료 보고 결정 협의 검토 조사 분석 계약 예산 인력 체계 기준 목표 과제
방안 대책 실적 성과 활동 행사 일정 장소 서류 양식 업무 담당 공개 처리 발급 접수 제출 안내 홍보 협력 구축 확대 지정 선정
심사 모집 채용 교체 보수 정비 설치 철거 공사 복구 예방 대응 단속 규정 지침 원칙 방침 의무 권한 책임 정보 시스템 서비스
고용 사용 증진 시대""".split())
COMPOUND_PARTICLE = ("입니다", "이었다", "이다", "이며", "이고", "에서는", "으로는", "에서", "으로", "에는", "에도", "부터", "까지", "에게", "은", "는", "이", "가", "을", "를",
                     "의", "에", "로", "와", "과", "도", "만", "및")
# 사전에 한 단어로 오른 말(붙여 씀이 맞음)
COMPOUND_OK = set("""공공기관 행정기관 국가기관 금융기관 교육기관 의료기관 언론기관 수사기관 사법기관 입법기관 집행기관 감독기관
위기관리 품질관리 인사관리 재무관리 자산관리 건강관리 사후관리 출입관리 생산관리 지방자치 사회보장 기본계획 도시계획
업무보고 연구개발 정보공개 정보처리 정보통신 개인정보 국정감사 행정처분 행정절차 행정지도 행정심판 공무집행 민원처리
예산안 결산서 기획재정 보건복지 고용노동 안전관리 환경관리 시설관리 교통정보 공개채용 특별채용 정기점검 정밀점검
기술지원 생활지원 사업계획 실시계획 국가정책 정부정책 공공정책 사회정책 경제정책 교육정책
평생교육 고등교육 의무교육 설문조사 유관기관 구비서류 증빙서류 중앙행정기관 고객센터 병역의무 요양시설 연구기관""".split())


def split_compound(stem: str) -> str | None:
    """'회의결과' → '회의 결과'. 뒷말이 COMPOUND_HEAD이고 앞말이 두 글자 이상인 경우만."""
    if stem in COMPOUND_OK or len(stem) < 4 or len(stem) > 10:
        return None
    for k in (3, 2):
        head = stem[-k:]
        if head in COMPOUND_HEAD and len(stem) - k >= 2:
            front = stem[:-k]
            if front[-1] in "어아여워와고게지켜쳐려겨해돼":
                return None  # '지켜보고'처럼 용언 + 보조 용언
            inner = split_compound(front) if len(front) >= 4 else None
            return f"{inner or front} {head}"
    return None


# 로컬 낱말 목록에서 쓰지 않을 말(동형이의어 오탐이 큰 것)
LOCAL_STOP = {"동일", "전수", "적기", "부자", "미리", "자", "제", "수위", "불", "모타", "카라", "오바", "블록", "펀드", "매뉴얼",
              "광부", "구배", "당해", "문장", "동", "기", "상기", "시스템", "카드", "버스", "센터", "데이터"}

# 띄어쓰기: 앞 두 음절이 한 단어를 이루는 말(붙여 써도 되는 것)
SI_WORDS = set("실시 지시 제시 명시 표시 게시 고시 공시 감시 개시 착시 중시 경시 응시 전시 무시 도시 수시 상시 정시 임시 일시 동시 즉시 당시 잠시 역시 투시 근시 원시 난시 직시 묵시 암시 계시 확시 등시 순시 평시 별시 차시 교시 회시 사시 가시 효시".split())
SI_FULL = set("서울시 부산시 대구시 인천시 광주시 대전시 울산시 세종시 수원시 성남시 고양시 용인시 부천시 안산시 안양시 남양주시 화성시 평택시 의정부시 시흥시 파주시 김포시 광명시 군포시 하남시 오산시 이천시 안성시 의왕시 양주시 구리시 포천시 여주시 동두천시 과천시 춘천시 원주시 강릉시 동해시 태백시 속초시 삼척시 청주시 충주시 제천시 천안시 공주시 보령시 아산시 서산시 논산시 계룡시 당진시 전주시 군산시 익산시 정읍시 남원시 김제시 목포시 여수시 순천시 나주시 광양시 포항시 경주시 김천시 안동시 구미시 영주시 영천시 상주시 문경시 경산시 창원시 진주시 통영시 사천시 김해시 밀양시 거제시 양산시 제주시 서귀포시 반드시 평상시 비상시 유사시 필요시 혼잡시 광역시 특별시 직할시 특례시 자치시 대도시 신도시 소도시 중소도시 위성도시 불시 비상시".split())
HU_WORDS = set("이후 직후 사후 오후 최후 전후 향후 식후 병후 산후 차후 추후 선후 기후 왕후 황후 제후 군후 영후 예후".split())
JUNG_WORDS = set("집중 도중 그중 연중 공중 존중 신중 비중 수중 의중 와중 궁중 시중 열중 편중 가중 이중 삼중 다중 정중 엄중 자중 적중 명중 군중 대중 민중 관중 청중 회중 밤중 산중 옥중 뇌중 혈중 기중 체중 상중 해중 망중 무중 은중 백중 몽중 좌중 차중 부중 원중 작중 장중 당중".split())
JUNG_ACT = set("모집 진행 회의 공사 운영 접수 검토 협의 조사 수사 작업 근무 통화 사용 수리 점검 시행 준비 개발 추진 교육 상담 심사 처리 이용 대기 수업 휴무 휴업 휴관 외출 출장 입원 치료 공모 신청".split())  # '모집중'의 '집중'처럼 끝 두 음절이 낱말이어도 띄움
JUNG_FULL = set("은연중 부재중 무의식중 한밤중 부지불식중 무심중 한여름중".split())
NAE_WORDS = set("가내 국내 시내 실내 관내 원내 기내 차내 당내 부내 체내 학내 사내 교내 도내 구내 군내 역내 연내 안내 흉내 이내 경내 장내 성내 궁내 문내 영내 읍내 면내 동내 촌내 해내 내내 청내 서내 관내 단내 냇내 곳내 시내 부대내 원내".split())
GAN_WORDS = set("시간 순간 공간 기간 중간 민간 야간 주간 월간 연간 인간 행간 신간 구간 격간 초간 년간 일간 산간 상간 방간 별간 세간 조간 석간 서간 문간 마간 객간 친간 칸간 강간 결간 이간 회간 국간 동간".split())
GAN_FULL = set("금명간 부지불식간 피차간 다자간 형제간 부자간 부부간 모녀간 부녀간 모자간 고부간 남매간 자매간 동기간 삽시간 일순간 일주간 사흘간 이틀간".split())
GAN_TIME = ("개월", "년", "일", "주", "주일", "시간", "동안", "사흘", "이틀", "달", "분", "초", "회")
DEUNG_WORDS = set("도등 멸등 고등 평등 고등 초등 중등 균등 대등 동등 열등 우등 차등 상등 하등 일등 이등 삼등 전등 로등 호등 광등 안등 관등 명등 정등 비등 급등 폭등 반등 등등 승등 촉등 점등 소등 가등 부등 석등 연등 화등".split())
# '-하다' 앞에 와도 띄어 쓰는 부사 등
ADVERBS = set("다시 모두 계속 먼저 직접 처음 우선 아직 바로 정말 절대 가장 제일 그냥 혼자 스스로 아무 무엇 누구 어디 언제 특별 별로 일단 결국 마침 다만 단지 오직 이제 지금 오늘 내일 어제 매일 매년 항상 자주 미처 차마 아예 전혀 무척 아주 대충 그대로 마음대로 이대로 그만 당장 서로 함께 같이 많이 빨리 미리 이미 미처 겨우 오래 일찍 더욱 매우 다 또".split())
EOPDA = set("까딱 꼼짝 끄떡 느닷 두서 뜬금 사정 서슴 하잘 거칠 끊임 틀림 관계 상관 문제 변함 빈틈 어김 쓸데 하염 영락 거침 아낌 다름 버릇 꾸밈 남김 가차 기탄 거리낌 막힘 부질 속절 스스럼 어처구니 어이 터무니 하릴 난데 대중 두말 시름 한량 그지 인정사정 여지 형편 철 맛 멋 재미 실 일 힘 값 낯 상 뜻 염치 손색 지각 주책 채신 체신 경황 정신 다시 더할 나위 맥 문제 볼품 보잘것 상관 성의 소용 숨김 수 쓸모 어림 엄두 영문 열 의미 이상 일 자비 재간 정처 주저 진배 하잘것 한도 허물 흠 흔적".split())
ITDA = set("지멸 관계 재미 뜻 값 멋 맛 실속 상관 일 힘 지각 맛깔 가만".split())
PARTICLE_END = set("을를이가은는도만에로와과서게고며면히리지요다께듯야여나랑자록려니데겠")
SPACING_EXTRA_OK = set("시작 노력 사용 이용 활용 생각 시도 준비 정리 해결 확인 검토 결정 마련 협조 요청".split())  # 앞말+공백+하다 오탐 줄이기용(목적어 생략 구어)

# ---------------------------------------------------------------------------


@dataclass
class Finding:
    line: int
    level: str  # 높음 / 확인 / 권장 / 통일
    kind: str
    found: str
    suggest: str
    basis: str
    in_quote: bool = False
    count: int = 1


def spans(line: str, pats) -> list[tuple[int, int]]:
    out = []
    for pat in pats:
        out += [(m.start(), m.end()) for m in re.finditer(pat, line)]
    return out


QUOTE_PATS = (r'"[^"\n]*"', r"“[^”\n]*”", r"'[^'\n]*'", r"‘[^’\n]*’")
TITLE_PATS = (r"「[^」\n]*」", r"｢[^｣\n]*｣", r"『[^』\n]*』", r"《[^》\n]*》", r"〈[^〉\n]*〉")
PAREN_PATS = (r"\([^()\n]*\)", r"\[[^\[\]\n]*\]")


def inside(pos: int, sp: list[tuple[int, int]]) -> bool:
    return any(a < pos < b for a, b in sp)


def mask(line: str) -> str:
    """인라인 코드, 링크 주소, URL, 전자 우편 주소를 같은 길이의 밑줄로 가린다."""
    blank = lambda m: "_" * len(m.group(0))
    line = re.sub(r"`[^`\n]*`", blank, line)
    line = re.sub(r"\]\([^)\n]*\)", lambda m: "]" + "_" * (len(m.group(0)) - 1), line)
    line = re.sub(r"(https?://|www\.)[^\s)\]]+", blank, line)
    line = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", blank, line)
    line = re.sub(r"(?<![\w])[\w-]+(\.[\w-]+)*\.(kr|com|net|org)(?![\w])[^\s)\]]*", blank, line)
    return line


def word_regex(key: str) -> str:
    """낱말 목록의 키를 정규식으로. '^'로 시작하면 정규식 그대로, 아니면 문자 그대로."""
    body = key[1:] if key.startswith("^") else re.escape(key)
    return rf"(?<![가-힣]){body}"


def load_local(enabled: bool) -> list[tuple[str, str, str, str]]:
    """references/local/terms-*.tsv: 대상, 다듬은 말, 종류, 출처(쪽)."""
    if not enabled or not LOCAL_DIR.is_dir():
        return []
    out, seen = [], set(PLAIN) | set(LOANWORDS) | set(AUTHORITY) | set(DISCRIM)
    for path in sorted(LOCAL_DIR.glob("terms-*.tsv")):
        for row in path.read_text(encoding="utf-8").splitlines():
            if not row.strip() or row.startswith("#"):
                continue
            cols = row.split("\t") + ["", "", "", ""]
            term, right, kind, src = (c.strip() for c in cols[:4])
            if (not term or term in seen or term in LOCAL_STOP or len(term) < 2 or len(term) > 15
                    or not re.search(H, term) or term == right):
                continue
            # 책의 '표현' 사례는 문장 단위라 짧은 낱말(위해, 등에)이 대상이면 엉뚱한 곳에 걸린다
            if kind == "표현" and (len(term.replace(" ", "")) < 4 or len(right) > 20):
                continue
            seen.add(term)
            out.append((term, right, kind or "순화", src))
    return out


# ---------------------------------------------------------------------------

MARKER = re.compile(
    r"^(\s*)(\d{1,2}\.(?!\s*\d{1,2}\.)|[가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허]\.|\d{1,2}\)|"
    r"[가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허]\)|\(\d{1,2}\)|\([가나다라마바사아자차카타파하]\)|[①-⑳]|[㉮-㉻])\s")
GANADA = "가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허"
CIRCLED_N, CIRCLED_G = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳", "㉮㉯㉰㉱㉲㉳㉴㉵㉶㉷㉸㉹㉺㉻"
WEEK = "월화수목금토일"


def marker_info(tok: str) -> tuple[int, int]:
    """항목 기호의 (단계, 순번). 단계 0=1. 1=가. 2=1) 3=가) 4=(1) 5=(가) 6=① 7=㉮"""
    if tok in CIRCLED_N:
        return 6, CIRCLED_N.index(tok) + 1
    if tok in CIRCLED_G:
        return 7, CIRCLED_G.index(tok) + 1
    inner = tok.strip("().")
    num = inner.isdigit()
    ordinal = int(inner) if num else GANADA.index(inner) + 1
    if tok.startswith("("):
        return (4 if num else 5), ordinal
    if tok.endswith(")"):
        return (2 if num else 3), ordinal
    return (0 if num else 1), ordinal


LEVEL_NAME = ["1.", "가.", "1)", "가)", "(1)", "(가)", "①", "㉮"]


# 시설·단체·행사 이름 끝에 붙는 말: 그 앞 낱말은 고유 명칭의 일부일 수 있다
NAME_SUFFIX = re.compile(r"(센터|센타|회관|문화관|복지관|체육관|도서관|학교|학원|마을|공원|협회|재단|조합|축제|강좌|교실|클럽|봉사단|식당|카페)|"
                         r"(원|관|단|홀)(?=$|[^가-힣]|[은는이가을를의에과와도])")


def check(text: str, doc_type: str = "기타", use_local: bool = True) -> list[Finding]:
    out: list[Finding] = []
    formal = doc_type in ("기안문", "보고서", "공고문")

    lines, fence = [], False
    for raw in text.splitlines():
        if raw.strip().startswith("```"):
            fence = not fence
            lines.append("")
            continue
        lines.append("" if fence else raw)

    def add(i, level, kind, found, suggest, basis, pos=None, sp=None):
        q = inside(pos, sp) if pos is not None and sp is not None else False
        out.append(Finding(i, level, kind, found, suggest, basis, q))

    # 문서에 나온 연도(연도 없는 날짜의 요일 확인용)
    years = re.findall(r"(?<!\d)(20\d{2}|19\d{2})(?:\.\s?\d{1,2}\.|년)", text)
    doc_year = int(years[0]) if years else None

    local_terms = load_local(use_local)
    term_hits: dict[str, Finding] = {}

    def term(i, level, kind, found, suggest, basis):
        """같은 낱말은 처음 나온 곳 하나로 모으고 횟수를 센다."""
        key = (kind, found)
        if key in term_hits:
            term_hits[key].count += 1
            return
        f = Finding(i, level, kind, found, suggest, basis)
        term_hits[key] = f
        out.append(f)

    stack: list[tuple[int, int, int]] = []  # 항목 기호: (들여쓰기, 단계, 순번)
    style_count = {"date_dot": 0, "date_kor": 0, "time_colon": 0, "time_kor": 0,
                   "hasipsio": 0, "haeyo": 0}
    daman = collections.Counter()  # (낱말, 쉼표 여부)

    for i, raw in enumerate(lines, start=1):
        if not raw.strip():
            continue
        line = mask(raw)
        qs = spans(line, QUOTE_PATS)
        ts = spans(line, TITLE_PATS)
        ps = spans(line, PAREN_PATS)

        def soft_ok(pos):
            """권장 규칙을 적용해도 되는 위치(직접 인용·법령명 안이 아님)."""
            return not inside(pos, qs) and not inside(pos, ts)

        # ── 1. 형식 ────────────────────────────────────────────────
        # 날짜
        for m in re.finditer(r"(?<![\d.])(\d{4})\.\s?(\d{1,2})\.\s?(\d{1,2})(\.?)(?![\d])", line):
            y, mo, d, last = m.groups()
            good = f"{y}. {mo}. {d}."
            if m.group(0) != good:
                add(i, "높음", "날짜 형식", m.group(0), good,
                    f"{RULE} 제7조⑤ — 연·월·일 자리에 온점, 온점 뒤 띄움, '일' 자리 온점 생략 불가", m.start(), qs)
        for m in re.finditer(r"(?<![\d.])(\d{4})\.\s?(\d{1,2})월", line):
            add(i, "높음", "날짜 형식", m.group(0), f"{m.group(1)}. {m.group(2)}.",
                f"{RULE} 제7조⑤ — 온점 표기와 '월' 글자를 섞지 않음", m.start(), qs)
        style_count["date_dot"] += len(re.findall(r"\d{4}\.\s?\d{1,2}\.", line))
        style_count["date_kor"] += len(re.findall(r"\d{4}년\s?\d{1,2}월", line))

        for m in re.finditer(r"(?<![\d.])(\d{1,2})\.\s?(\d{1,2})(?=\((?:월|화|수|목|금|토|일)\))", line):
            add(i, "높음", "날짜 형식", m.group(0), f"{m.group(1)}. {m.group(2)}.",
                f"{RULE} 제7조⑤ — '일' 자리 온점 생략 불가(요일 괄호 앞에도 온점)", m.start(), qs)
        for m in re.finditer(r"(?<![\d])(\d{1,2}\.\s\d{1,2}\.)\s+\((?=([^)]*)\))", line):
            wk = re.fullmatch(r"[월화수목금토일]", m.group(2) or "")
            add(i, "높음" if wk else "확인", "날짜 뒤 괄호 띄움", m.group(0), m.group(1) + "(",
                f"{RULE} 제7조⑤ — 날짜 끝 온점 뒤 괄호는 붙임(예: 2026. 12. 8.(화))", m.start(), qs)
        for m in re.finditer(r"(?<![\d.])(\d{2})\.\s?(\d{1,2})\.\s?(\d{1,2})\.?(?![\d])", line):
            add(i, "확인", "날짜 형식", m.group(0), f"20{m.group(1)}. {int(m.group(2))}. {int(m.group(3))}.",
                f"{RULE} 제7조⑤ — 연도는 네 자리로, 온점 뒤 띄움", m.start(), qs)
        for m in re.finditer(r"(?<![\d.])\d{4}\.\s(\d{1,2})\.\s(\d{1,2})\.", line):
            if m.group(1).startswith("0") or m.group(2).startswith("0"):
                term(i, "통일", "날짜 형식", m.group(0), re.sub(r"(?<=\s)0(\d)", r"\1", m.group(0)), "공문서 관행 — 월·일 앞자리 0을 쓰지 않음")

        # 요일 확인
        for m in re.finditer(r"(?:(\d{4})(?:\.\s?|년\s?))?(\d{1,2})(?:\.\s?|월\s?)(\d{1,2})(?:\.|일)?\s?\(([월화수목금토일])\)", line):
            y = int(m.group(1)) if m.group(1) else doc_year
            if not y:
                continue
            try:
                real = WEEK[datetime.date(y, int(m.group(2)), int(m.group(3))).weekday()]
            except ValueError:
                add(i, "높음", "없는 날짜", m.group(0), "날짜 확인", "달력에 없는 날짜", m.start(), qs)
                continue
            if real != m.group(4):
                lv = "높음" if m.group(1) else "확인"
                note = "" if m.group(1) else f"(연도가 없어 문서의 {y}년으로 계산)"
                add(i, lv, "요일 불일치", m.group(0), f"({real}){note}", f"{y}. {m.group(2)}. {m.group(3)}.은 {real}요일", m.start(), qs)

        # 요일·날짜 괄호 뒤 조사 띄움
        for m in re.finditer(r"\(([월화수목금토일])\)\s(까지|부터|에서|에는|에|의|로|으로|은|는)(?=[\s,.]|$)", line):
            add(i, "높음", "조사 띄어 씀", m.group(0), f"({m.group(1)}){m.group(2)}", "한글 맞춤법 제41항 — 조사는 앞말에 붙여 씀", m.start(), qs)

        # 시각
        for m in re.finditer(r"(\d{1,2}):(\d{2})\s?(AM|PM|am|pm|a\.m\.|p\.m\.)", line):
            add(i, "높음", "시각 형식", m.group(0), "24시각제(예: 15:20)", f"{RULE} 제7조⑤", m.start(), qs)
        for m in re.finditer(r"(?<![가-힣])(오전|오후|저녁|새벽|밤|낮)\s?(\d{1,2})시(\s?(\d{1,2})분|\s?반)?", line):
            style_count["time_kor"] += 1
            if formal:
                h = int(m.group(2)) + (12 if m.group(1) in ("오후", "저녁", "밤") and int(m.group(2)) < 12 else 0)
                mi = m.group(4) or ("30" if m.group(3) and "반" in m.group(3) else "00")
                add(i, "확인", "시각 형식", m.group(0), f"{h:02d}:{int(mi):02d}",
                    f"{RULE} 제7조⑤ — 24시각제, 시·분 글자 대신 쌍점(특별한 사유가 있으면 예외)", m.start(), qs)
        style_count["time_colon"] += len(re.findall(r"(?<!\d)\d{1,2}:\d{2}(?!\d)", line))
        for m in re.finditer(r"(\d{1,2})시(\d{1,2})분", line):
            add(i, "높음", "단위 띄어 씀", m.group(0), f"{m.group(1)}시 {m.group(2)}분", "한글 맞춤법 제43항 — 단위 명사는 띄어 씀", m.start(), qs)

        # 물결표 띄어쓰기
        for m in re.finditer(r"(?<!~)(\S)(\s+~\s*|~\s+)(?=\S)(?!~)", line):
            if "~~" in line[max(0, m.start() - 1):m.end() + 1]:
                continue
            if re.match(r"[가-힣요다]~\s", m.group(0)) and not re.search(r"\d", line[m.end():m.end() + 3]):
                continue  # 문장 끝 물결표(따로 봄)
            add(i, "높음", "물결표 띄어 씀", m.group(0).strip(), m.group(1) + "~", "문장 부호 17.(물결표) — 앞뒤 말에 붙여 씀", m.start(), qs)

        # 쌍점
        for m in re.finditer(r"([가-힣A-Za-z)]+)\s+:(?=\s|$|[^\d/])", line):
            if m.group(1) == "붙임":
                continue
            add(i, "높음", "쌍점 띄어쓰기", m.group(0), m.group(1) + ":", "문장 부호 6.(쌍점) — 앞말에 붙이고 뒤는 띄움", m.start(), qs)
        for m in re.finditer(r"(?<![\d:])([가-힣]{2,}):(?=[가-힣(])", line):
            if not inside(m.start(), qs):
                add(i, "확인", "쌍점 띄어쓰기", m.group(0), m.group(1) + ": ", "문장 부호 6.(쌍점) — 쌍점 뒤는 한 칸 띄움", m.start(), qs)

        # 붙임 쌍점
        m = re.match(r"^\s*붙임\s*:", line)
        if m:
            add(i, "높음", "붙임 표시", m.group(0).strip(), "붙임  (쌍점 없이 두 타)", f"{RULE_S} 제4조④ — '붙임' 다음 쌍점 없이 띄우고 첨부물 이름", m.start())

        # 끝 표시(기안문)
        if doc_type == "기안문":
            m = re.search(r"(^|\s)끝\s*$", line)
            if m and not re.search(r"끝\.\s*$", line):
                add(i, "높음", "끝 표시", "끝", "끝.", f"{RULE_S} 제4조⑤ — '끝' 뒤 마침표", m.start())
            m = re.search(r"\S( )끝\.\s*$", line)
            if m:
                add(i, "확인", "끝 표시", line.strip()[-6:], "두 타(두 칸) 띄우고 끝.", f"{RULE_S} 제4조⑤, 행정업무운영 편람 — 마지막 글자 뒤 두 타", m.start())

        # 공고 번호·차례의 '제'
        for m in re.finditer(r"(?<![가-힣])제\s+([\d○]+)", line):
            add(i, "높음", "접두사 띄어 씀", m.group(0), "제" + m.group(1), "한글 맞춤법 제43항 다만 — '제-'는 접두사라 붙여 씀", m.start(), qs)

        # 숫자 자릿점
        for m in re.finditer(r"(?<![\d,.])\d+(?:,\d+)+(?![\d,])", line):
            g = m.group(0).split(",")
            if max(len(x) for x in g) <= 2:
                continue  # 1,2,3 같은 나열
            if not re.fullmatch(r"\d{1,3}(,\d{3})+", m.group(0)):
                add(i, "높음", "숫자 자릿점", m.group(0), "세 자리마다 쉼표", "숫자 표기 — 자릿점은 세 자리마다(오타 확인)", m.start(), qs)

        # 항목 기호 순서
        attach = re.match(r"^\s*붙임\s*:?\s*(?=\d|$)", raw)
        if attach:
            stack.clear()  # 붙임 목록은 본문 항목과 따로 센다
        mk = MARKER.match(raw[attach.end():] if attach else raw)
        if mk and doc_type != "법령문":  # 법령문은 조·항·호·목 체계라 따로 보지 않는다
            lv, no = marker_info(mk.group(2))
            # 문서마다 들여쓰기가 들쭉날쭉하므로 기호의 단계와 순서만 본다.
            while stack and stack[-1][1] > lv:
                stack.pop()
            prev = stack[-1] if stack else None
            if prev and prev[1] == lv:
                if no not in (prev[2] + 1, 1):
                    add(i, "확인", "항목 순서", mk.group(2), f"{LEVEL_NAME[lv]} 단계의 다음 순번", f"{RULE_S} 제2조① — 오름차순·가나다순")
                stack[-1] = (0, lv, no)
            else:
                if prev and lv > prev[1] + 1:
                    add(i, "확인", "항목 기호 단계", mk.group(2),
                        f"{LEVEL_NAME[prev[1]]} 다음 단계는 {LEVEL_NAME[prev[1] + 1]}", f"{RULE_S} 제2조① — 1. 가. 1) 가) (1) (가) ① ㉮ 순서")
                stack.append((0, lv, no))

        # 개인 정보
        for m in re.finditer(r"(?<!\d)\d{6}-[1-4]\d{6}(?!\d)", line):
            add(i, "높음", "개인 정보 노출", m.group(0)[:8] + "******", "가림", "개인정보 보호법 — 주민등록번호 노출 금지", m.start())

        # ── 2. 한글 전용 ────────────────────────────────────────────
        for m in re.finditer(r"(?<![A-Za-z0-9_\-./])[A-Za-z][A-Za-z&'.\-/]*[A-Za-z]|(?<![A-Za-z0-9_])[A-Z](?=[가-힣])", line):
            tok = m.group(0)
            if inside(m.start(), ps) or inside(m.start(), ts):
                continue
            if re.fullmatch(r"O{2,}", tok):
                term(i, "확인", "숨김표", tok, "○" * len(tok), "문장 부호 — 숨길 때는 숨김표 ○(로마자 O 아님)")
                continue
            if re.fullmatch(r"(?i)(k?m|cm|mm|kg|mg|ml|kw|kwh|mw|gw|hz|db|ha|ppm|bps|mbps|gbps|gb|mb|tb|kb|ph|cc|lx|km/h|m/s|g)", tok):
                continue
            if "_" in line[max(0, m.start() - 1):m.end() + 1]:
                continue
            after = line[m.end():m.end() + 1]
            if after == "(" and re.match(r"\(\s*[가-힣]", line[m.end():]):
                term(i, "높음", "한글 전용(순서)", tok + "(…)", "한글 명칭(원어) 순서로", LAW + " — 한글을 먼저, 외국 글자는 괄호 안")
            else:
                term(i, "확인", "한글 전용", tok, "한글로 쓰거나 '한글(원어)'", LAW + " — 외국 글자는 괄호 안에만")
        for m in re.finditer(r"[一-鿿]+", line):
            if not inside(m.start(), ps):
                term(i, "확인", "한글 전용", m.group(0), "한글로 쓰거나 '한글(漢字)'", LAW + " — 한자는 괄호 안에만")

        # ── 3. 낱말 ──────────────────────────────────────────────
        for wrong, right in LOANWORDS.items():
            for m in re.finditer(word_regex(wrong), line):
                if not inside(m.start(), ts):
                    add(i, "높음", "외래어 표기", m.group(0), right, "외래어 표기법", m.start(), qs)
        for table, kind, level, basis in ((PLAIN, "쉬운 말", "권장", "쉬운 말 — 어려운 한자어·외국어"),
                                          (AUTHORITY, "권위적 표현", "권장", "공공언어 — 권위적·고압적 표현"),
                                          (DISCRIM, "차별적 표현", "권장", "공공언어 — 차별적 표현")):
            for key, right in table.items():
                for m in re.finditer(word_regex(key), line):
                    if soft_ok(m.start()):
                        term(i, level, kind, m.group(0), right, basis)
        for wrong, right, kind, src in local_terms:
            for m in re.finditer(rf"(?<![가-힣]){re.escape(wrong)}", line):
                if not soft_ok(m.start()):
                    continue
                if kind == "띄어쓰기" and re.fullmatch(r"[가-힣]{1,2}드[리려립렸릴린]\w*", wrong.replace(" ", "")) and " " not in wrong:
                    continue  # '알려드립니다'처럼 보조 용언 붙여 쓰기 허용
                level = "높음" if kind == "표기" and "OCR" not in src else "확인" if kind in ("표기", "띄어쓰기", "맞춤법") else "권장"
                term(i, level, f"책 사례({kind})", wrong, right or "책 참고", src)
        for m in re.finditer(r"(?<![가-힣])동\s(건|사업|회의|법|규정|기관|위원회|시스템|계획|사항|기간|조|항|공사|제도)" + PJ, line):
            if soft_ok(m.start()):
                term(i, "권장", "쉬운 말", m.group(0), "이 " + m.group(1), "쉬운 말 — 한문 투 지시어 '동(同)'")
        for m in re.finditer(r"(?<![가-힣])기\s(통보|제출|설치|참석|시행|지급|안내|송부|발송|접수|신청)", line):
            if soft_ok(m.start()):
                term(i, "권장", "쉬운 말", m.group(0), "이미 " + m.group(1), "쉬운 말 — 한문 투 '기(旣)'")
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s?(두|불|매|착)(?=$|[^가-힣]|[을를이은는의에도과와만])", line):
            u = {"두": "마리", "불": "달러", "매": "장", "착": "벌"}[m.group(2)]
            term(i, "권장", "단위", m.group(0), f"{m.group(1)}{u}", "쉬운 말 — 한자식 단위")
        for m in re.finditer(r"(?<![\d.])(\d+)인(?=$|[^가-힣]|[을를이은는의에도과와만])", line):
            if not re.match(r"\s?(가구|승|분|용|실|조|석|가족|체제)", line[m.end():]):
                term(i, "권장", "단위", m.group(0), f"{m.group(1)}명", "쉬운 말 — 사람 수는 '명'(2인승·1인 가구처럼 굳은 말은 그대로)")
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s?평(?![가-힣])|평당", line):
            term(i, "권장", "단위", m.group(0), "㎡ / 3.3㎡당", "법정 계량 단위 — 면적은 ㎡")

        # ── 4. 문장 ──────────────────────────────────────────────
        for m in re.finditer(r"(보여|되어|쓰여|불려|읽혀|짜여|놓여|잡혀|믿겨|열려|닫혀|갇혀|쫓겨|씌여|나뉘어)(지|져|진|질|짐|집|졌)", line):
            fixed = {"보여": "보이", "되어": "되", "쓰여": "쓰이", "불려": "불리", "읽혀": "읽히", "짜여": "짜이",
                     "놓여": "놓이", "잡혀": "잡히", "믿겨": "믿기", "열려": "열리", "닫혀": "닫히", "갇혀": "갇히",
                     "쫓겨": "쫓기", "씌여": "쓰이", "나뉘어": "나뉘"}[m.group(1)]
            add(i, "높음", "이중 피동", m.group(0), fixed + "-", "이중 피동(-이-/-되- + -어지다) — 한 번만", m.start(), qs)
        for m in re.finditer(r"잊혀(지|져|진|질)", line):
            add(i, "확인", "이중 피동", m.group(0), "잊히-", "『표준국어대사전』 — '잊히다'", m.start(), qs)

        TRANSLATION = [
            (r"에\s?(대하여|대해서?|대한)(?![가-힣])", "알맞은 조사(-을/를, -에게, -의, -은/는)", "번역 투 '-에 대하여/대한'"),
            (r"에\s?있어(서)?(?![가-힣])", "-에서, -할 때, -은/는", "번역 투 '-에 있어서'"),
            (r"[을를]\s?통(해|하여|한)(?![가-힣])", "-으로, -하여", "번역 투 '-을 통하여'"),
            (r"(?:으)?로\s?인(하여|해|한)(?![가-힣])", "-으로, - 때문에", "번역 투 '-로 인하여'"),
            (r"에\s?의(하여|해|한|하면)(?![가-힣])", "근거면 '-에 따라', 수단이면 '-으로'", "번역 투 '-에 의하여'"),
            (r"에\s?관(하여|해서?)(?![가-힣])", "빼거나 조사로", "번역 투 '-에 관하여'"),
            (r"[을를]\s?필요로\s?(하|한)", "-이 필요하다", "번역 투 '-을 필요로 하다'"),
            (r"에\s?위치(한|하고|하며|해|하는)", "-에 있는", "번역 투 '-에 위치한'"),
            (r"(회의|행사|간담회|모임|토론회|설명회|발표회|협의회|시연회|기자회견|보고회|워크숍|세미나|연시회|협약식)[을를]\s?(갖|가졌|가진|가질|가지)", "열다, 하다", "번역 투 '-을 갖다'"),
            (r"중에\s?있(다|으며|습니다|음|는)", "-하고 있다", "번역 투 '-중에 있다'"),
            (r"것으로\s?(나타났|나타남|나타나)", "사실이면 바로 서술", "번역 투 '-것으로 나타나다'"),
            (r"함에\s?있어(서)?", "-할 때", "번역 투 '-함에 있어서'"),
            (r"(?:[는은]|[가-힣]ㄴ|할|을)지\s?여부", "-지(여부 빼기)", "의미 중복 '-지 여부'"),
            (r"(?<![가-힣])약\s?\d[\d,.]*\s?(?:만|천|억)*\s?여(?=\s?[가-힣%])", "'약 ○' 또는 '○여'", "의미 중복 — 어림수 표지 겹침"),
            (r"(?<![가-힣])매\s?[\d가-힣]{1,6}\s?마다", "'매 ○' 또는 '○마다'", "의미 중복 '매 ~마다'"),
            (r"(?<![가-힣])각\s[가-힣]{1,8}별(로|$|\s)", "'○별로' 또는 '각 ○'", "의미 중복 '각 ~별'"),
            (r"기간\s?동안", "'기간' 또는 '동안'", "의미 중복"),
            (r"미리\s?예약", "예약", "의미 중복"),
            (r"과반수\s?이상", "과반수", "의미 중복"),
            (r"미리\s?예견", "예견", "의미 중복"),
            (r"함께\s?동행", "동행", "의미 중복"),
            (r"안내\s?알림|알림\s?안내", "'안내' 또는 '알림'", "의미 중복"),
            (r"([가-힣]+의\s){2,}[가-힣]+의\s", "'-의' 하나 이상 빼기", "관형격 '-의' 연쇄"),
            (r"제\d+조(의\d+)?(\s?제\d+항)?(\s?제\d+호)?의\s?규정에\s?(의하면|따르면|의하여|따라)", "제○조에 따르면", "군더더기 '-의 규정에'"),
            (r"(?<![가-힣])내지(?![가-힣])", "'부터 ~까지' 또는 '또는'", "뜻이 두 가지인 '내지'"),
            (r"[했였]어야\s?했", "-해야 했", "과거 시제 겹침"),
            (r"(?<![가-힣])(여러|각|모든|많은)\s[가-힣]{1,6}들(?=[\s,.을를이가은는의에과와도])", "'-들' 빼기", "습관적 복수 '-들'"),
            (r"(요구|요청)(된다|됩니다|되며|되고|되어|되는)", "-해야 한다 / 주체를 밝혀 능동으로", "불필요한 피동"),
            (r"해당되(는|어|며|고|다|지|면|므로|었|ㄴ|니|기)", "해당하-", "피동 — '해당하다'로 충분"),
            (r"(예방|유발|결합|전환|누락|완화|개선|소개|송금|경감|조장|확산|감소|증가|향상|증진|활성화|정착|접목|연계|단축|축소|구체화|극대화|최소화|가동|강화|입증|해소)시(키|켜|킨|킬|켰)", "-하-", "불필요한 사동 '-시키다'"),
            (r"(?<![가-힣])(그러고\s?나서)", "그 뒤(선택)", "문체 — 표준어지만 구어"),
            (r"다시\s?재(건|개|발급|확인|검토|가동)", "재- 또는 다시 -", "의미 중복"),
            (r"공사를\s?착공", "공사를 시작 / 착공", "의미 중복"),
            (r"더불어\s?함께|함께\s?공존", "함께 / 공존", "의미 중복"),
            (r"(유무|진위)\s?여부", "유무 / 진위", "의미 중복"),
            (r"접수\s?받", "접수하 / 받", "의미 중복('접수'에 '받음'이 들어 있음)"),
            (r"[가-힣](어|워|아|여)지게\s?(된|되|됩)", "-어진다 / -게 된다 중 하나", "피동 겹침"),
            (r"(?<![가-힣])(문의|협조|참석|제출)\s?바람(?![가-힣])", "-해 주시기 바랍니다", "고압적 종결"),
            (r"귀하께서|(?<![가-힣])(어르신|고객)분들", "귀하가 / 어르신들", "높임 과잉"),
        ]
        for pat, sug, basis in TRANSLATION:
            for m in re.finditer(pat, line):
                if soft_ok(m.start()):
                    term(i, "권장", "표현", m.group(0).strip(), sug, basis)

        # 자문 쓰임, 일체/일절, 불구하고
        for m in re.finditer(r"자문을\s?(받|얻|구하|요청)", line):
            add(i, "확인", "낱말 쓰임", m.group(0), "자문하다 / 자문에 응하다", "『표준국어대사전』 — '자문'은 묻는다는 뜻", m.start(), qs)
        for m in re.finditer(r"일체(?=[^.]{0,15}(않|없|못|금지|마시|말|불가|불허))", line):
            add(i, "확인", "낱말 쓰임", "일체", "일절", "『표준국어대사전』 — 부정·금지에는 '일절'", m.start(), qs)
        for m in re.finditer(r"[가-힣]+에\s불구하고", line):
            add(i, "확인", "조사", m.group(0), m.group(0)[:-5] + "에도 불구하고", "'-에도 불구하고'가 바른 꼴", m.start(), qs)

        # 직접 인용 뒤 '고'
        for m in re.finditer(r"[”\"]고(?=[\s,.]|$)", line):
            add(i, "높음", "인용 조사", m.group(0), m.group(0)[0] + "라고", "『표준국어대사전』 — 직접 인용은 조사 '라고'", m.start())

        # 보도 자료: 자기 기관 3인칭 '밝혔다'
        if doc_type == "보도자료":
            m = re.search(r"^[^\"“”]*?([가-힣○]+(?:부|청|처|원|시|군|구|위원회|공단|공사|재단|센터|도))(\([^)]*\))?(은|는)\s[^\"“”]*?(라고|다고|했다고)\s?밝혔다", line)
            if m:
                add(i, "확인", "보도 자료 문체", m.group(1) + m.group(3) + " … 밝혔다", m.group(1) + m.group(3) + " … 한다",
                    "보도 자료 — 기관이 스스로 낸 자료에서 자기 기관을 3인칭으로 인용하지 않음", m.start())

        # 공고문·안내문: 신청자 행위의 '접수'
        if doc_type in ("공고문", "안내문"):
            for m in re.finditer(r"(방문|우편|온라인|전자\s?우편|이메일|인터넷|팩스)\s?접수", line):
                term(i, "권장", "독자 관점", m.group(0), m.group(1) + " 제출", "공공언어 — 신청자에게는 '제출'(기관 처리 문맥이면 그대로)")

        # ── 5. 어문 규범 간이 점검 ────────────────────────────────────
        # 숫자 + 만/천/억/여 + 단위
        for m in re.finditer(r"(\d[\d,.]*)((?:만|천|억|조)+)?(여)?(명|개국|개소|가구|세대|건|곳|회|차례|가지|마리|권|톤|원|개|년|일|시간|주)" + PJ, line):
            if (m.group(2) or m.group(3)) and not (doc_type == "법령문" and m.group(4) == "원"):
                add(i, "높음", "단위 띄어 씀", m.group(0), f"{m.group(1)}{m.group(2) or ''}{m.group(3) or ''} {m.group(4)}",
                    "한글 맞춤법 제43항 — 단위 명사는 띄어 씀(아라비아 숫자 바로 뒤만 붙임 허용)", m.start(), qs)
        for m in re.finditer(r"(?<![가-힣])(두|세|네|다섯|여섯|여러|몇)(가지|명|개|번|곳|차례|분|시간)(?![가-힣])", line):
            if m.group(0) == "여러분":
                continue  # 대명사 '여러분'
            add(i, "높음", "단위 띄어 씀", m.group(0), f"{m.group(1)} {m.group(2)}", "한글 맞춤법 제43항 — 수 관형사와 단위 명사는 띄어 씀", m.start(), qs)
        for m in re.finditer(r"(?<![가-힣])(총|각)(\d[\d,.]*[가-힣]*)", line):
            add(i, "높음", "관형사 띄어 씀", m.group(0), f"{m.group(1)} {m.group(2)}", "한글 맞춤법 제2항 — '총', '각'은 관형사라 띄어 씀", m.start(), qs)
        for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?(?:%|세|명|원|개|건|년|개월|일|주|시간|분|회|배|만|천|억|점|㎡|㎞|km|m|kg)?)(이상|이하|미만|초과|이내|이전|이후)(?=[\s,.)의에은는을를이가도로인]|$)", line):
            add(i, "높음", "띄어쓰기", m.group(0), f"{m.group(1)} {m.group(2)}", "한글 맞춤법 제2항 — '이상·이하·미만·이내' 등은 명사라 띄어 씀", m.start(), qs)
        for m in re.finditer(r"(\d+\s?(?:일|주|주일|개월|년|시간))(내|전|후)(?=[\s,.)에의로]|$)", line):
            add(i, "높음", "띄어쓰기", m.group(0), f"{m.group(1)} {m.group(2)}", "한글 맞춤법 제2항 — '내·전·후'는 명사라 띄어 씀", m.start(), qs)
        for m in re.finditer(r"(\d+\s?(?:일|주|주일|개월|년|시간|달))\s(간|경|가량)(?![가-힣])", line):
            add(i, "높음", "접미사 띄어 씀", m.group(0), m.group(1) + m.group(2), "한글 맞춤법 제2항 — 접미사 '-간·-경·-가량'은 붙여 씀", m.start(), qs)
        for m in re.finditer(r"([\d/]+)\s가량", line):
            add(i, "높음", "접미사 띄어 씀", m.group(0), m.group(1) + "가량", "한글 맞춤법 제2항 — 접미사 '-가량'은 붙여 씀", m.start(), qs)

        # 명사 + 시/후/중/내/간 붙여 씀(확인)
        for m in re.finditer(r"(?<![가-힣])([가-힣]{2,}?)(시|후|중|내|간)(?=(?:에는|에도|에서|에|의|부터|까지|로|인|입니다|이다|이며|이고|이었|일|[\s,.)·]|$))", line):
            word, suf = m.group(1), m.group(2)
            full = word + suf
            last2 = full[-2:]
            nxt = line[m.end():m.end() + 2]
            if suf in ("시", "후", "내", "간") and nxt[:1] in ("인", "일") or suf != "중" and nxt.startswith("이"):
                continue
            noun_end = word[-2:] in ("평가", "참가", "추가", "증가", "휴가", "허가", "인가", "공개", "연기", "변경", "보수", "점검", "교체", "이사", "출장", "결재", "제출", "신청", "입주", "이주", "수주", "발주", "외주")
            if suf == "시" and not noun_end and (last2 in SI_WORDS or full in SI_FULL or word[-1] in "하되주보오가아어이우으"):
                continue
            if suf == "후" and last2 in HU_WORDS:
                continue
            if suf == "중" and (last2 in JUNG_WORDS and word not in JUNG_ACT or full in JUNG_FULL):
                continue
            if suf == "내" and (last2 in NAE_WORDS or word[-1] in "아어여해타러겨뎌보지펴"):
                continue
            if suf == "간" and (last2 in GAN_WORDS or full in GAN_FULL or word.endswith(GAN_TIME)):
                continue
            if inside(m.start(), qs):
                continue
            add(i, "확인", "띄어쓰기", full, f"{word} {suf}",
                "한글 맞춤법 제42항 — 의존 명사 '시·후·중·내·간'은 띄어 씀(한 단어로 굳은 말은 붙임)", m.start(), qs)

        # 없다·있다 붙여 씀(한 단어로 굳은 말 제외)
        for m in re.finditer(r"(?<![가-힣])([가-힣]{2,})(없|있)(이|다|는|음|으|어|었|고|게|을|던|지)", line):
            w, v = m.group(1), m.group(2)
            if w in (EOPDA if v == "없" else ITDA) or w[-1] in "하되었았였아어여해워와춰려겨쳐져혀":
                continue
            add(i, "확인", "띄어쓰기", m.group(0), f"{w} {v}{m.group(3)}",
                "한글 맞춤법 제2항 — '없다·있다'는 띄어 씀(끊임없다·재미있다처럼 한 단어로 굳은 말만 붙임)", m.start(), qs)

        # 조사·'이다' 띄어 씀
        for m in re.finditer(r"([가-힣])\s(까지|부터)(?=[\s,.]|$)", line):
            add(i, "높음", "조사 띄어 씀", m.group(0), m.group(1) + m.group(2), "한글 맞춤법 제41항 — 조사는 앞말에 붙여 씀", m.start(), qs)
        for m in re.finditer(r"([가-힣]{2,})\s(입니다|이다|이며|이고|이므로|이니)(?=[\s,.]|$)", line):
            add(i, "높음", "조사 띄어 씀", m.group(0), m.group(1) + m.group(2), "한글 맞춤법 제41항 — 서술격 조사 '이다'는 붙여 씀", m.start(), qs)
        for m in re.finditer(r"[가-힣]*(?:[가-힣]및|및[가-힣])[가-힣]*", line):
            add(i, "높음", "띄어쓰기", m.group(0), m.group(0).replace("및", " 및 ").strip(), "한글 맞춤법 제45항 — '및'은 앞뒤를 띄어 씀", m.start(), qs)
        for m in re.finditer(r"(?<![가-힣])([가-힣]{2,})등(?=[\s,.을를이의에은도과)]|$)", line):
            if (m.group(1) + "등")[-2:] in DEUNG_WORDS:
                continue
            add(i, "확인", "띄어쓰기", m.group(0), m.group(1) + " 등", "한글 맞춤법 제45항 — 의존 명사 '등'은 띄어 씀", m.start(), qs)
        for m in re.finditer(r"(?<![가-힣])([가-힣]{2,})\s(하다|할|한다|하는|하고|하여|하기|합니다|하였|했|하게|하며|하면|되는|된다|되어|됩니다|되었|될|되도록|되며)(?=[\s,.]|$)", line):
            w = m.group(1)
            if w[-1] in PARTICLE_END or w in ADVERBS or w in SPACING_EXTRA_OK or w.endswith(("적", "만큼", "대로", "처럼")):
                continue
            add(i, "확인", "접미사 띄어 씀", m.group(0), w + m.group(2), "한글 맞춤법 제2항 — 명사에 붙는 '-하다·-되다'는 붙여 씀", m.start(), qs)

        # 맞춤법
        for m in re.finditer(r"([가-힣]*?)([가-힣])(율|률)", line):
            head, prev, cur = m.groups()
            want = "율" if jong(prev) in (0, NIEUN) else "률"
            if cur != want:
                add(i, "높음", "율/률", m.group(0), head + prev + want, "한글 맞춤법 제11항 붙임 1 — 모음·ㄴ 뒤 '율', 그 밖 '률'", m.start(), qs)
        for m in re.finditer(r"(^|[^\d○OX]|[가-힣]+)년(도|수|월일)", line):
            pre = m.group(1)
            word = pre + "년" + m.group(2)
            if pre and re.match(r"[\d○OX]", pre[-1:]):
                continue
            if word.endswith(("학년도", "신년도", "구년도", "작년도", "금년도", "내년도", "전년도", "명년도", "익년도", "당년도", "생년월일", "평년도", "차년도")):
                continue  # 한 단어이거나 '1차년도'(아래에서 따로 봄)
            if pre.strip() == "" or re.match(r"[가-힣]", pre[-1:]):
                add(i, "높음", "두음 법칙", word.strip(), word.strip().replace("년", " 연" if pre.endswith(" ") or pre == "" else "연", 1).strip(),
                    "한글 맞춤법 제10항 — 단어 첫머리 '년'은 '연'(숫자 뒤 단위 '년'은 그대로)", m.start(), qs)
        for m in re.finditer(r"\d차년도", line):
            add(i, "높음", "두음 법칙", m.group(0), m.group(0).replace("년도", " 연도"), "한글 맞춤법 제10항 — '1차 연도'", m.start(), qs)
        MISC = [
            (r"읍니다", "습니다", "한글 맞춤법 — '-습니다'"),
            (r"([가-힣]+)스런(?=[\s,.]|$)", r"\1스러운", "한글 맞춤법 — '-스럽다'의 관형형은 '-스러운'"),
            (r"삼가하", "삼가", "표준어 — 기본형 '삼가다'"),
            (r"걸맞는", "걸맞은", "형용사 관형형 '-은'"),
            (r"알맞는", "알맞은", "형용사 관형형 '-은'"),
            (r"함으로서", "함으로써", "수단·방법은 '-으로써'"),
            (r"됬", "됐", "한글 맞춤법 제35항 붙임 2"),
            (r"(?<![가-힣])안되(요|서)", r"안 돼\1", "한글 맞춤법 제35항 붙임 2, 부사 '안' 띄어 씀"),
            (r"되요(?![가-힣])", "돼요", "한글 맞춤법 제35항 붙임 2"),
            (r"갯수", "개수", "한글 맞춤법 제30항"),
            (r"촛점", "초점", "한글 맞춤법 제30항"),
            (r"댓가", "대가", "한글 맞춤법 제30항"),
            (r"(?<![가-힣])(그리고|그러나|그런데|그러므로|그래서),", r"\1", "『문장 부호 해설』 쉼표 — '그리고·그러나' 같은 일반 접속어 뒤에는 쓰지 않는 것이 원칙"),
        ]
        for pat, rep, basis in MISC:
            for m in re.finditer(pat, line):
                kind = "문장 부호" if "문장 부호" in basis else "맞춤법"
                add(i, "확인" if kind == "문장 부호" else "높음", kind, m.group(0), m.expand(rep) if "\\" in rep else rep, basis, m.start(), qs)
        # 감수 지침서·행정문서 보고서에서 자주 나온 오류(오탐이 낮은 것만)
        EXTRA = [
            # (정규식, 고칠 말, 근거, 등급, 종류)
            (r"오랫만", "오랜만", "표준어 — '오랜만'", "높음", "맞춤법"),
            (r"짜집기", "짜깁기", "표준어 — '짜깁기'", "높음", "맞춤법"),
            (r"풍지박산", "풍비박산", "표준어 — '풍비박산'", "높음", "맞춤법"),
            (r"사기충전", "사기충천", "표준어 — '사기충천'", "높음", "맞춤법"),
            (r"야밤도주", "야반도주", "표준어 — '야반도주'", "높음", "맞춤법"),
            (r"동거동락", "동고동락", "표준어 — '동고동락'", "높음", "맞춤법"),
            (r"서슴치", "서슴지", "기본형 '서슴다'", "높음", "맞춤법"),
            (r"머리속", "머릿속", "한글 맞춤법 제30항(사이시옷)", "높음", "맞춤법"),
            (r"노래말", "노랫말", "한글 맞춤법 제30항(사이시옷)", "높음", "맞춤법"),
            (r"존대말", "존댓말", "한글 맞춤법 제30항(사이시옷)", "높음", "맞춤법"),
            (r"(?<![가-힣])(뒷|윗)쪽", None, "한글 맞춤법 제30항 — 된소리·거센소리 앞에는 사이시옷을 쓰지 않음", "높음", "맞춤법"),
            (r"므로써", "-ㅁ으로써", "'-므로'(이유)와 '-ㅁ으로써'(수단)를 섞은 꼴", "높음", "맞춤법"),
            (r"(?<![가-힣])(만듬|힘듬)", None, "한글 맞춤법 — 'ㄹ' 받침 용언의 명사형은 '-ㄻ'(만듦·힘듦)", "높음", "맞춤법"),
            (r"예\s?[,/·]\s?아니오", "예/아니요", "표준어 — 대답하는 말은 '아니요'", "높음", "맞춤법"),
            (r"(?<![가-힣])(어디|무엇|누구|언제)던(지)?(?=\s)", None, "선택은 '-든', 과거 회상은 '-던'", "높음", "맞춤법"),
            (r"(수행|연구|개선|검토|추진|시행|운영|활용|협조|참여|준비|진행|실시|관리|지원|제출)(도록|고자)(?![가-힣])", None,
             "한글 맞춤법 제40항 — '하'를 통째로 줄일 수 없음(수행하도록·수행토록)", "높음", "맞춤법"),
            (r"하지\s?안(습|았|는|아|고)", None, "'아니하-'의 준말은 '않-'", "높음", "맞춤법"),
            (r"(?<![가-힣])않\s?(되|돼|된)", None, "부정 부사는 '안'(안 되다)", "높음", "맞춤법"),
            (r"(?<=[어아여해워와돼봐져켜려러쳐])야(하|한|할|함|합|했)(?=$|[\s,.)는다고며여지면니])", None,
             "한글 맞춤법 제47항 — '-어야 하다'는 띄어 씀(붙여 쓰기 허용 안 됨)", "높음", "띄어쓰기"),
            (r"(?<![가-힣])만(\d+)\s?(세|살|개월)", None, "관형사 '만'은 띄어 씀", "높음", "띄어쓰기"),
            (r"(?<![가-힣])(이|그|저)\s때(?![가-힣]|문)", None, "'이때·그때·저때'는 한 단어", "높음", "띄어쓰기"),
            (r"(?<![가-힣])각\s종(?![가-힣])", "각종", "'각종'은 한 단어", "높음", "띄어쓰기"),
            (r"(면|서는)\s?안(되|된|됩|됨|돼)(?![가-힣]*[가-힣]\s?(것|점))", None, "부사 '안'은 띄어 씀(안 되다)", "높음", "띄어쓰기"),
            (r"는데\s(기여|도움|필요한|드는|어려움|비해)", None, "의존 명사 '데'(일·것·경우)는 띄어 씀", "확인", "띄어쓰기"),
            (r"(카드|대금|요금|어음|금액)\s?결재", None, "돈을 치르는 것은 '결제', 승인은 '결재'", "확인", "낱말 쓰임"),
            (r"(이미지|생산성|효율성|만족도|경쟁력|편의성|인지도)\s?재고", None, "높이는 것은 '제고', 다시 생각하는 것은 '재고'", "확인", "낱말 쓰임"),
            (r"난이도가?\s?(높|낮)", None, "어려운 정도는 '난도'('난이도'는 어렵고 쉬운 정도)", "확인", "낱말 쓰임"),
            (r"(?<=[가-힣])(에|의|을|를|하여|으로|에게)(필요한|필요하|대한|관한|따른|따라|위한|위하여|해당하는|관하여|대하여)(?=[\s,.]|$)", None,
             "한글 맞춤법 제2항 — 조사 뒤 다음 어절은 띄어 씀", "확인", "띄어쓰기"),
            (r"(?<=[가-힣요다])~(?=\s*$|\s*[.!?]|\s+[가-힣])", "마침표나 느낌표", "문장 부호 — 문장 끝 물결표는 규정에 없는 쓰임", "확인", "문장 부호"),
        ]
        for pat, rep, basis, lv, kind in EXTRA:
            for m in re.finditer(pat, line):
                g = m.group(0)
                if lv == "높음" and kind == "맞춤법" and NAME_SUFFIX.match(line[m.end():]):
                    lv_m = "확인"  # '동거동락센터'처럼 시설·단체 이름일 수 있음
                else:
                    lv_m = lv
                if rep is None:
                    rep_s = {"뒷쪽": "뒤쪽", "윗쪽": "위쪽", "만듬": "만듦", "힘듬": "힘듦"}.get(g)
                    if rep_s is None:
                        if "던" in g:
                            rep_s = g.replace("던", "든")
                        elif kind == "맞춤법" and (g.endswith("도록") or g.endswith("고자")):
                            rep_s = re.sub(r"(도록|고자)$", r"하\1", g)
                        elif g.startswith("하지"):
                            rep_s = re.sub(r"안", "않", g, count=1)
                        elif g.startswith("않"):
                            rep_s = "안 " + g[1:].lstrip()
                        elif "야" in g and kind == "띄어쓰기" and not g.startswith("만"):
                            rep_s = g.replace("야", "야 ", 1)
                        elif g.startswith("만"):
                            rep_s = "만 " + g[1:].lstrip()
                        elif "때" in g:
                            rep_s = g.replace(" ", "")
                        elif re.search(r"안(되|된|됩|됨|돼)", g):
                            rep_s = re.sub(r"\s?안(되|된|됩|됨|돼)", r" 안 \1", g)
                        elif "는데" in g:
                            rep_s = g.replace("는데", "는 데")
                        elif "결재" in g:
                            rep_s = g.replace("결재", "결제")
                        elif "재고" in g:
                            rep_s = g.replace("재고", "제고")
                        elif kind == "띄어쓰기" and re.search(r"(필요|대한|관한|따른|따라|위한|위하여|해당하는|관하여|대하여)$", g):
                            rep_s = re.sub(r"(필요한|필요하|대한|관한|따른|따라|위한|위하여|해당하는|관하여|대하여)$", r" \1", g)
                        elif "난이도" in g:
                            rep_s = g.replace("난이도", "난도")
                        else:
                            rep_s = rep or ""
                else:
                    rep_s = rep
                add(i, lv_m, kind, g, rep_s, basis + (" — 이름이면 고치지 않음" if lv_m != lv else ""), m.start(), qs)
        # 자주 틀리는 낱말·외래어·띄어쓰기(책 하나에 맞추지 않고 두루 나오는 것만)
        # 고칠 말: 문자열이면 m.expand로 펼침("\1" 같은 역참조 가능), JOIN이면 첫 공백을 없앰
        JOIN = object()
        COMMON = [
            (r"(?<![가-힣])몇\s?일(?=간|동안|째|$|[\s,.?에은을이의도까부만])", "며칠", "한글 맞춤법 제27항 붙임 2 — '며칠'", "높음", "맞춤법"),
            (r"뗄래야", "떼려야", "어미 '-려야'('-ㄹ래야'는 비표준)", "높음", "맞춤법"),
            (r"(?<![가-힣])(할|볼|갈|알)래야(?=\s)", None, "어미 '-려야'('-ㄹ래야'는 비표준)", "높음", "맞춤법"),
            (r"높(히|힌|힐|힘|힙|혀|혔)", None, "기본형 '높이다'", "높음", "맞춤법"),
            (r"가팔르", "가파르", "기본형 '가파르다'", "높음", "맞춤법"),
            (r"하룻\s?동안", "하루 동안", "'하루 동안'(사이시옷 없이 띄어 씀)", "높음", "맞춤법"),
            (r"(?<![가-힣])금새(?![가-힣]*[값돈])", "금세", "'금시에'의 준말은 '금세'('금새'는 물건값)", "확인", "맞춤법"),
            (r"(?<![가-힣])(가만이|굳건이|꼼꼼이|솔직이|조용이|무사이)", None, "한글 맞춤법 제51항 — '-하다'가 붙는 어근 뒤에는 '-히'", "높음", "맞춤법"),
            (r"(깊숙히|일일히|틈틈히|곰곰히|번번히|따뜻히|간간히|겹겹히|나날히|낱낱히|더욱히)", None, "한글 맞춤법 제51항 — 분명히 '이'로만 나는 것은 '-이'", "높음", "맞춤법"),
            (r"눈쌀", "눈살", "표준어 — '눈살'", "높음", "맞춤법"),
            (r"찌프리", "찌푸리", "표준어 — '찌푸리다'", "높음", "맞춤법"),
            (r"사그러(들|든|듭|지|진|져|졌)", r"사그라\1", "표준어 — '사그라들다·사그라지다'", "높음", "맞춤법"),
            (r"부숴지", "부서지", "'부서지다'(부수어지다의 준말 아님)", "높음", "맞춤법"),
            (r"(?<![가-힣])늘상(?![가-힣])", "늘, 항상", "표준어 — '늘상'은 비표준", "높음", "맞춤법"),
            (r"설레이", "설레", "기본형 '설레다'", "높음", "맞춤법"),
            (r"애닯", "애달프-", "표준어 규정 제20항 — '애달프다'", "높음", "맞춤법"),
            (r"실날같", "실낱같", "표준어 — '실낱같다'", "높음", "맞춤법"),
            (r"움추(리|려|렸|린|릴)", None, "표준어 — '움츠리다'", "높음", "맞춤법"),
            (r"여지껏", "여태껏", "표준어 — '여태껏·이제껏'", "높음", "맞춤법"),
            (r"(?<![가-힣])(농사|나무|장사|사냥)군(?![단대인사])", r"\1꾼", "한글 맞춤법 제54항 — 그 일을 하는 사람은 '-꾼'", "높음", "맞춤법"),
            (r"안스러", "안쓰러", "표준어 — '안쓰럽다'", "높음", "맞춤법"),
            (r"삼가(해|하)(?=[야서도주고기며지면니]|$|\s)", "삼가", "기본형 '삼가다'(삼가해→삼가)", "높음", "맞춤법"),
            (r"(쌈지돈|주머니돈|나루배)", None, "한글 맞춤법 제30항(사이시옷)", "확인", "맞춤법"),
            (r"도찐개찐", "도긴개긴", "표준어 — '도긴개긴'", "높음", "맞춤법"),
            (r"(?<![가-힣])시들은", "시든", "'ㄹ' 받침 용언의 관형형은 'ㄹ'이 탈락함", "높음", "맞춤법"),
            (r"(?<![가-힣])뒤쳐(지|져|진|질|졌)", r"뒤처\1", "뒤에 남는 것은 '뒤처지다'('뒤쳐지다'는 뒤집히다)", "확인", "낱말 쓰임"),
            (r"(?<![가-힣])가름(하|한|할|합|함|하여|해)", r"갈음\1", "대신하는 것은 '갈음', 나누거나 판단하는 것은 '가름'", "확인", "낱말 쓰임"),
            (r"(?<![가-힣])저번\s?달", "지난달", "'지난달'(한 단어)", "확인", "맞춤법"),
            (r"(?<![가-힣])([일이삼사오육칠팔구]?(천|백|십))\s([일이삼사오육칠팔구]?(백|십))", JOIN,
             "한글 맞춤법 제44항 — 수는 만 단위로 띄어 씀(삼천오백)", "높음", "띄어쓰기"),
            (r"(?<![가-힣])([일이삼사오육칠팔구십백천]{2,})(명|개|권|곳|건|원|살|마리|그루)(?=[\s,.의이을은도]|$)", None,
             "한글 맞춤법 제43항 — 단위 명사는 띄어 씀", "높음", "띄어쓰기"),
            # 외래어 표기
            (r"맘모스", "매머드", "외래어 표기법 — 'mammoth'", "높음", "외래어"),
            (r"펜데믹", "팬데믹", "외래어 표기법 — 'pandemic'", "높음", "외래어"),
            (r"이메지", "이미지", "외래어 표기법 — 'image'", "높음", "외래어"),
            (r"플래쉬", "플래시", "외래어 표기법 제3장 — 어말 [ʃ]는 '시'", "높음", "외래어"),
            (r"싸이즈", "사이즈", "외래어 표기법 제1장 제4항 — 파열음·마찰음에 된소리 안 씀", "높음", "외래어"),
            (r"스라이드", "슬라이드", "외래어 표기법 — 'slide'", "높음", "외래어"),
            (r"꽁트", "콩트", "외래어 표기법 — 'conte'", "높음", "외래어"),
            (r"아젠(다|더)", "어젠다(의제)", "외래어 표기법 — 'agenda'", "높음", "외래어"),
            (r"매스터", "마스터", "외래어 표기법 — 'master'", "높음", "외래어"),
            (r"스트릿", "스트리트", "외래어 표기법 — 'street'", "높음", "외래어"),
            (r"져널", "저널", "외래어 표기법 — 'journal'", "높음", "외래어"),
            (r"악세(사|서)리", "액세서리", "외래어 표기법 — 'accessory'", "높음", "외래어"),
            (r"(?<![가-힣])타겟", "타깃", "외래어 표기법 — 'target'", "높음", "외래어"),
            (r"(?<![가-힣])화이팅", "파이팅", "외래어 표기법 — 'fighting'", "높음", "외래어"),
            (r"바베큐", "바비큐", "외래어 표기법 — 'barbecue'", "높음", "외래어"),
            (r"에어콘", "에어컨", "외래어 표기법 — 'air conditioner'", "높음", "외래어"),
            (r"(?<![가-힣])쥬스", "주스", "외래어 표기법 제3장 — 'ㅈ' 뒤 이중 모음 안 씀", "높음", "외래어"),
            # 띄어쓰기
            (r"(인터넷|온라인|사이버|계약|규정|서류|절차|관계|형식|통계|회계|행정|외관|사실|편의|업무|법) 상(?=에서|의|으로|에|은|$|[\s,.])",
             JOIN, "한글 맞춤법 제41항 — 접미사 '-상'은 붙여 씀", "높음", "띄어쓰기"),
            (r"([가-힣]) 수록(?=[\s,.]|$)", "ㄹ수록", "어미 '-ㄹ수록'은 붙여 씀", "높음", "띄어쓰기"),
            (r"듯\s(?=하[다고며여지게니면였겠]|했|합|한(?=\s))", JOIN, "보조 형용사 '듯하다'는 붙여 씀", "높음", "띄어쓰기"),
            (r"(?<![가-힣])(마음|물|땅|꿈|숲|가슴|머릿|뱃) 속(?=[에의으을은]|까지|만|\s|$|[,.])", JOIN, "'마음속·물속·땅속' 등은 한 단어", "높음", "띄어쓰기"),
            (r"[”\"’']\s+(라고|하고|라는|라며|이라고|이라는)(?![가-힣])", None, "직접 인용 조사 '라고'는 붙여 씀", "높음", "띄어쓰기"),
            (r"(?<![가-힣])([가-힣]+화) (하(?=[다고여는며면기지게겠였]|$)|할(?=[\s,.]|수|$)|해(?=[\s,.서야도요]|$)|했|합니|됩니|되(?=[다고어었며면기지는]|$)|된(?=[\s,.]|$)|될(?=[\s,.]|$)|돼|됐)",
             JOIN, "한글 맞춤법 — 접미사 '-화하다·-화되다'는 붙여 씀", "높음", "띄어쓰기"),
            (r"(?<![가-힣])우리(과|팀|부서|기관|회사|군청|시청|구청|도청|센터|학교|마을)(?=[\s,.은는이가을를의에도와]|$)",
             None, "'우리'는 대명사라 띄어 씀('우리나라·우리말'만 한 단어)", "높음", "띄어쓰기"),
            (r"(?<![가-힣])적극(?![적화])([가-힣]{2})(하|할|한|해|했|합)", None, "부사 '적극'은 뒷말과 띄어 씀", "확인", "띄어쓰기"),
            # 낱말 쓰임
            (r"(정부|기관|부처|위원회|회사|학교|국가|단체|협회|기업|당국|시청|구청|군청|도청|법원|국회)에게", None,
             "'에게'는 사람·동물에 씀, 단체·기관에는 '에'", "확인", "낱말 쓰임"),
        ]
        SPECIAL = {"가만이": "가만히", "굳건이": "굳건히", "꼼꼼이": "꼼꼼히", "솔직이": "솔직히", "조용이": "조용히", "무사이": "무사히",
                   "할래야": "하려야", "볼래야": "보려야", "갈래야": "가려야", "알래야": "알려야",
                   "쌈지돈": "쌈짓돈", "주머니돈": "주머닛돈", "나루배": "나룻배"}
        for pat, rep, basis, lv, kind in COMMON:
            for m in re.finditer(pat, line):
                g = m.group(0)
                if rep is JOIN:
                    rep_s = g.replace(" ", "", 1)
                elif rep == "ㄹ수록":
                    if jong(m.group(1)) != 8 or m.group(1) in "을를":
                        continue  # '자료를 수록'처럼 동사 '수록하다'
                    rep_s = g.replace(" ", "")
                elif rep is not None:
                    rep_s = m.expand(rep) if "\\" in rep else rep
                elif g in SPECIAL:
                    rep_s = SPECIAL[g]
                    if rep_s == g:
                        continue
                elif g.startswith("높"):
                    rep_s = "높" + {"히": "이", "힌": "인", "힐": "일", "힘": "임", "힙": "입", "혀": "여", "혔": "였"}[g[1]]
                elif re.match(r"[일이삼사오육칠팔구십백천]{2,}", g):
                    num = re.match(r"[일이삼사오육칠팔구십백천]+", g).group(0)
                    rep_s = num + " " + g[len(num):]
                elif g.endswith("히"):
                    rep_s = g[:-1] + "이"
                elif g.startswith("움추"):
                    rep_s = "움츠" + g[2:]
                elif g.startswith("우리"):
                    rep_s = "우리 " + g[2:]
                elif g.startswith("적극"):
                    rep_s = "적극 " + g[2:]
                elif g.endswith("에게"):
                    rep_s = g[:-2] + "에"
                elif kind == "띄어쓰기":
                    rep_s = re.sub(r"\s+", "", g)
                else:
                    rep_s = ""
                add(i, lv, kind, g, rep_s, basis, m.start(), qs)
        # 평가에서 놓친 것(2차)
        NEW = [
            # (정규식, 고칠 말 함수, 근거, 등급, 종류)
            (r"(\d{1,2}:\d{2}|\d+(?:월|일|시|주|년|분기))(예정)", lambda m: f"{m.group(1)} {m.group(2)}",
             "한글 맞춤법 제2항 — '예정'은 명사라 띄어 씀", "높음", "띄어쓰기"),
            (r"(\d+월)(중|말|초)(?=$|[\s,.)에의까부으로은는이]|입니다)", lambda m: f"{m.group(1)} {m.group(2)}",
             "한글 맞춤법 제42항 — '중·말·초'는 띄어 씀", "높음", "띄어쓰기"),
            (r"(?<![가-힣])(?<!잘\s)안(됨|됩니다|된다|되어|되었|되면|되는|될)(?![가-힣])", lambda m: "안 " + m.group(1),
             "부사 '안'은 띄어 씀(안 되다). '일이 잘 안되다·안돼 보이다'의 한 단어 '안되다'면 그대로", "확인", "띄어쓰기"),
            (r"(?<![가-힣])아니(되|된|됨|됩|돼|됐)", lambda m: "아니 " + m.group(1) + " (또는 안 " + m.group(1) + ")",
             "한글 맞춤법 제2항 — '아니 되다'는 띄어 씀", "높음", "띄어쓰기"),
            (r"\(\s+[^()\n]*?\S\s*\)|\([^()\n]*?\S\s+\)", lambda m: "(" + m.group(0)[1:-1].strip() + ")",
             "문장 부호 — 괄호 안쪽은 띄우지 않음", "높음", "문장 부호"),
            (r"(?<![가-힣])([가-힣]{2})\s(됐|되었|되어|돼|됨|되면|되는|되고|되지|된(?=\s)|될(?=\s))", lambda m: m.group(1) + m.group(2),
             "한글 맞춤법 — 접미사 '-되다'는 붙여 씀(명사 뒤 '되다'가 '…이 되다'면 그대로)", "확인", "띄어쓰기"),
            # 권장
            (r"(?<![가-힣])미([가-힣]{2,4})\s시(?=$|[\s,]|에는|에도|에)", lambda m: f"{m.group(1)}하지 않으면 / {m.group(1)}하지 않았을 때",
             "쉬운 말 — '미○○ 시'는 풀어 씀('시' → '때')", "권장", "쉬운 말"),
            (r"(?<![가-힣])(외출|출장|방문|이용|사용|신청|제출|퇴실|입실|퇴근|출근|발생|도착|이동|변경|취소|분실|훼손)\s시(?=$|[\s,]|에는|에도|에)",
             lambda m: f"{m.group(1)}할 때", "쉬운 말 — '시(時)'는 '때'로", "권장", "쉬운 말"),
            (r"에\s?한(함|한다|합니다|하여|해)", lambda m: "에만 해당함 / ~만",
             "쉬운 말 — '~에 한함'은 '~만'·'~에만 해당함'으로", "권장", "쉬운 말"),
            (r"((?:[가-힣]*일|날|날짜|때|시점|시각|당시|\d{1,2}\.)\)?)로부터(?=\s|$|[,.])", lambda m: m.group(1) + "부터",
             "번역 투 '-로부터' — 시점에는 '-부터'(출처·주체 '기관으로부터 받은'은 그대로)", "권장", "번역 투"),
            (r"(이?)라\s함은", lambda m: "(이)란",
             "쉬운 말 — '~라 함은'은 '~(이)란'으로(법령 정형 문구라 법령문은 그대로 둬도 됨)", "권장", "쉬운 말"),
        ]
        for pat, fn, basis, lv, kind in NEW:
            for m in re.finditer(pat, line):
                if kind == "띄어쓰기" and lv == "확인" and m.groups() and (m.group(1) in ADVERBS or m.group(1)[-1] in PARTICLE_END):
                    continue  # '3년이 되었다'처럼 조사가 붙은 말
                if lv == "권장" and not soft_ok(m.start()):
                    continue
                if kind == "문장 부호" and not m.group(0)[1:-1].strip():
                    continue
                if any(f.line == i and m.group(0).strip() in f.found for f in out):
                    continue  # 다른 규칙이 이미 짚은 곳
                add(i, lv, kind, m.group(0), fn(m), basis, m.start(), qs)
        for m in re.finditer(r"(?<![가-힣])([가-힣]+)\s시(?=$|[\s,]|에는|에도|에)", line):
            w = m.group(1)
            if re.match(r"\s*:", line[m.end():]):
                continue  # '일 시 :'처럼 한 자씩 띄운 항목 이름
            if jong(w[-1]) == 8 and w != "서울" and soft_ok(m.start()) and not any(f.line == i and m.group(0) in f.found for f in out):
                add(i, "권장", "쉬운 말", m.group(0), w + " 때", "쉬운 말 — '-ㄹ 시'는 '-ㄹ 때'로", m.start(), qs)
        if re.match(r"^\s*ㅇ\s", raw):
            add(i, "확인", "항목 기호", "ㅇ", "○", f"{RULE_S} 제2조① 단서 — 특수 기호 ○(한글 자모 ㅇ 아님)", 0)
        for m in re.finditer(r"[가-힣]+[는은던을]\s지(?=\s?(모르|알|확인|여부|의문|궁금|검토|살펴|점검|파악|판단|따져))", line):
            add(i, "높음", "띄어쓰기", m.group(0), m.group(0).replace(" 지", "지"),
                "한글 맞춤법 — 막연한 의문의 어미 '-는지'는 붙여 씀(시간 경과 '한 지 3년'만 띄움)", m.start(), qs)
        if doc_type in ("법령문", "공고문"):
            for m in re.finditer(r"(?<![가-힣])[가-힣]*[하되있]는\s때(에는|에|부터)?", line):
                add(i, "확인", "시제 호응", m.group(0), "-ㄹ 때 / -려는 경우", "아직 일어나지 않은 일의 조건은 '-ㄹ 때'(감수 지침서)", m.start(), qs)
        if doc_type == "법령문":
            for m in re.finditer(r"각\s?호의\s?1(?!\d)", line):
                add(i, "높음", "법령 표현", m.group(0), "각 호의 어느 하나", "알기 쉬운 법령 정비 기준", m.start(), qs)
            for m in re.finditer(r"(전조|전항|동조|동항|본조)의?\s?규정", line):
                add(i, "확인", "법령 표현", m.group(0), "제○조(조 번호를 밝힘)", "알기 쉬운 법령 정비 기준", m.start(), qs)
        for m in re.finditer(r"동·식물|승·하차|국·공립|송·수신|수·출입|인·허가|임·직원|직·간접|통·폐합|국·내외|국내·외|신·구|상·하수도|민·관", line):
            add(i, "높음", "가운뎃점", m.group(0), m.group(0).replace("·", ""),
                "문장 부호 — 한 단어로 굳은 말에는 가운뎃점을 쓰지 않음", m.start(), qs)
        for m in re.finditer(r"([가-힣])·([가-힣]{2})(?![가-힣])", line):
            if m.group(0) in ("제·개정",) or re.fullmatch(r"[가-힣]·[가-힣]{2}", m.group(0)):
                pre = line[max(0, m.start() - 1):m.start()]
                if not re.match(r"[가-힣]", pre):
                    term(i, "권장", "표현", m.group(0), "본딧말을 풀어 씀(예: 제정·개정)", "공공언어 — 한 음절로 줄인 가운뎃점 묶음은 풀어 쓰면 읽기 쉬움")

        # 괄호
        bare = re.sub(r"^\s*(\d{1,2}|[가-힣])\)", " ", line)
        bare = re.sub(r"(?<![\d(])0\d{1,2}\)\s?\d", " ", bare)  # 전화 지역 번호
        if bare.count("(") != bare.count(")"):
            add(i, "확인", "괄호 짝", line.strip()[:30], "괄호 짝 확인", "문장 부호 — 괄호는 짝을 맞춤")
        for m in re.finditer(r"\([^()\n]*\([^()\n]*\)[^()\n]*\)", line):
            add(i, "확인", "괄호 겹침", m.group(0)[:30], "바깥 괄호를 대괄호 [ ]로", "문장 부호 12.(1)(대괄호) — 괄호 안에 또 괄호를 쓸 때 바깥은 대괄호", m.start(), qs)

        # 긴 문장
        for sent in re.split(r"(?<=[.?!])\s+", line):
            n = len(re.findall(H, sent))
            if n >= 100 and soft_ok(line.find(sent[:10])):
                add(i, "권장", "긴 문장", sent.strip()[:25] + "…", f"나눌 곳 검토({n}자)", "공공언어 — 한 문장에 개념 하나, 50자 안팎에서 끊을 곳 확인")

        # 문체 통일 집계
        style_count["hasipsio"] += len(re.findall(r"(니다|십시오|니까)[.?!]", line))
        style_count["haeyo"] += len(re.findall(r"[가-힣](요|죠)[.?!]", line))
        for m in re.finditer(r"(?<![가-힣])(다만|특히|한편|또한|아울러)(,|\s)", line):
            daman[(m.group(1), m.group(2) == ",")] += 1

    # ── 문서 단위 ────────────────────────────────────────────────
    if doc_type == "기안문" and not re.search(r"(^|\s)끝\.?\s*$", text, re.M):
        out.append(Finding(len(lines), "확인", "끝 표시", "(없음)", "본문 마지막에 두 타 띄우고 '끝.'", f"{RULE_S} 제4조⑤"))
    if style_count["date_dot"] and style_count["date_kor"] and doc_type in ("기안문", "보고서", "공고문"):
        out.append(Finding(0, "통일", "날짜 형식 혼용", "2026. 1. 1. / 2026년 1월 1일", "한 가지로(공문서는 온점 표기)", f"{RULE} 제7조⑤"))
    if style_count["time_colon"] and style_count["time_kor"]:
        out.append(Finding(0, "통일", "시각 형식 혼용", "14:00 / 오후 2시", "한 가지로(공문서는 24시각제)", f"{RULE} 제7조⑤"))
    if style_count["hasipsio"] and style_count["haeyo"] and doc_type in ("기안문", "공고문", "안내문"):
        out.append(Finding(0, "통일", "문체 혼용", f"하십시오체 {style_count['hasipsio']}곳 / 해요체 {style_count['haeyo']}곳",
                           "하십시오체로", "공공언어 — 공식 안내는 하십시오체로 통일"))
    for w in sorted({w for w, _ in daman}):
        if not (daman[(w, True)] and daman[(w, False)]):
            continue
        out.append(Finding(0, "통일", "쉼표 혼용", f"{w}, / {w}", "한 가지로", "문장 부호 — '다만·특히·한편' 뒤 쉼표는 문서 안에서 통일"))

    # 항목 기호 뒤 띄움 혼용: '○내용'과 '○ 내용'
    for sym in "□○◦◎■●-※":
        tight = [i for i, l in enumerate(lines, 1) if re.match(rf"^\s*{re.escape(sym)}[가-힣]", l)]
        loose = [i for i, l in enumerate(lines, 1) if re.match(rf"^\s*{re.escape(sym)}\s+\S", l)]
        if tight and loose:
            few = tight if len(tight) <= len(loose) else loose
            out.append(Finding(few[0], "통일", "항목 기호 띄움 혼용", f"{sym}내용 / {sym} 내용",
                               f"한 가지로(붙임 {len(tight)}곳, 띄움 {len(loose)}곳)", "문장 부호 — 항목 기호 뒤 띄어쓰기는 문서 안에서 통일"))

    # 원어 괄호 혼용: 한글 뒤 원어를 (SNS)와 [KDI]처럼 다른 괄호로 묶음
    orig = {"(": [], "[": []}
    for i, raw in enumerate(lines, start=1):
        l = mask(raw)
        q = spans(l, QUOTE_PATS) + spans(l, TITLE_PATS)
        for m in re.finditer(r"[가-힣]\s?([(\[])([A-Za-z][A-Za-z0-9&.\-·/ ]{0,30})([)\]])(?![(_])", l):
            if (m.group(1) == "(") != (m.group(3) == ")") or inside(m.start(1), q):
                continue
            orig[m.group(1)].append((i, m.group(1) + m.group(2) + m.group(3)))
    if orig["("] and orig["["]:
        few, many = sorted(("(", "["), key=lambda k: len(orig[k]))
        name = {"(": "소괄호", "[": "대괄호"}
        out.append(Finding(orig[few][0][0], "통일", "원어 괄호 혼용", f"{orig['('][0][1]} / {orig['['][0][1]}",
                           f"{name[many] + '로 맞춤' if len(orig[few]) < len(orig[many]) else '한 가지로'}(소괄호 {len(orig['('])}곳, 대괄호 {len(orig['['])}곳)",
                           "문장 부호 — 원어 병기 괄호는 문서 안에서 한 가지로(감수 지침서 p.103)"))

    # 복합 명사 띄어쓰기: 같은 문서 안에 띄운 꼴이 있으면 통일, 없으면 확인
    if True:
        masked_lines = [mask(l) for l in lines]
        spaced = {}
        for l in masked_lines:
            for m in re.finditer(r"(?<![가-힣])([가-힣]{2,})\s(?=([가-힣]{2,}))", l):
                second = m.group(2)
                for p in COMPOUND_PARTICLE:
                    if second.endswith(p) and len(second) - len(p) >= 2:
                        second = second[:-len(p)]
                        break
                spaced.setdefault(m.group(1) + second, m.group(1) + " " + second)
        seen_c = set()
        for i, l in enumerate(masked_lines, start=1):
            qq, tt = spans(l, QUOTE_PATS), spans(l, TITLE_PATS)
            for m in re.finditer(r"[가-힣]{4,}", l):
                if inside(m.start(), tt) or (m.start() > 0 and l[m.start() - 1] in "(「『"):
                    continue
                word = m.group(0)
                nxt = l[m.end():m.end() + 1]
                pj = next((p for p in COMPOUND_PARTICLE if word.endswith(p) and len(word) - len(p) >= 3), "")
                stripped = word[:-len(pj)] if pj else ""
                stem, fixed = word, split_compound(word)
                if (pj == "의" and stripped.endswith("회")) or (pj == "과" and stripped.endswith("성")):
                    stem, fixed = stripped, split_compound(stripped)  # '이사회의'는 '이사회 + 의'
                elif not fixed and stripped:
                    after = l[m.end():m.end() + 6]
                    if pj in ("과", "와") and (nxt == "" or nxt in ")(·/-☎,"
                                                or re.match(r"\s{2,}|\s*(담당|과장|팀장|주무관|사무관|전화|연락처|☎)", after)):
                        continue  # '민원제도과'처럼 부서 이름
                    stem, fixed = stripped, split_compound(stripped)
                if not fixed:
                    for cand in (word, stripped):
                        if cand and cand in spaced and len(cand) >= 4:
                            stem, fixed = cand, spaced[cand]
                            break
                if not fixed or stem in seen_c:
                    continue
                seen_c.add(stem)
                in_q = inside(m.start(), qq)
                name_like = (re.match(r"\s?\(\s*(\d+\s*점|별지|별표|서식|제\s?\d+\s?호)", l[m.end():])
                             or stem.endswith(("계획서", "이력서", "신청서", "확인서", "동의서", "명세서", "강좌", "프로그램", "센터", "대장"))
                             or re.match(r"[가-힣 ]{0,20}?(조례|법률|시행령|시행규칙|규칙|규정|훈령|예규|고시|법)(?=$|[^가-힣]|[에의을를은는이가과와로])", l[m.end():]))
                if name_like:
                    out.append(Finding(i, "확인", "띄어쓰기(복합 명사)", stem, fixed,
                                       "한글 맞춤법 제2항·제50항 — 서식·지표·시설·프로그램·법령 이름이면 붙여 둠(이름인지 확인)", in_q))
                elif stem in spaced:
                    out.append(Finding(i, "통일", "띄어쓰기(복합 명사)", stem, fixed,
                                       "한글 맞춤법 제2항 — 같은 문서에 띄운 꼴이 있음(원칙은 띄어 씀)", in_q))
                else:
                    out.append(Finding(i, "확인", "띄어쓰기(복합 명사)", stem, fixed,
                                       "한글 맞춤법 제2항·제50항 — 일반 명사구는 띄어 씀(전문 용어·고유 명칭이면 붙임 허용)", in_q))

    # 책 사례(local) 후보가 다른 규칙의 후보와 겹치면 근거에 쪽만 덧붙이고 하나로 합친다.
    merged = []
    for f in out:
        if f.kind.startswith("책 사례"):
            twin = next((g for g in out if g is not f and not g.kind.startswith("책 사례") and g.line == f.line
                         and (f.found in g.found or g.found in f.found)), None)
            if twin:
                twin.basis += f"; {f.basis}"
                continue
        merged.append(f)
    out = merged

    seen, uniq = set(), []
    for f in out:
        key = (f.line, f.kind, f.found)
        if key not in seen:
            seen.add(key)
            uniq.append(f)
    order = {"높음": 0, "확인": 1, "통일": 2, "권장": 3}
    return sorted(uniq, key=lambda f: (order[f.level], f.line))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", help="검사할 파일 경로(표준 입력은 -)")
    parser.add_argument("--type", default="기타", choices=TYPES, help="문서 종류(기본: 기타)")
    parser.add_argument("--json", action="store_true", help="JSON으로 출력")
    parser.add_argument("--no-local", action="store_true", help="references/local의 낱말 목록을 쓰지 않음")
    args = parser.parse_args()
    if args.path == "-":
        text = sys.stdin.read()
    elif Path(args.path).suffix.lower() in (".hwp", ".hwpx", ".docx", ".pdf"):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from extract import extract  # 한글·워드·PDF는 글을 뽑아서 본다
        text = extract(Path(args.path))
    else:
        text = open(args.path, encoding="utf-8").read()
    findings = check(text, args.type, not args.no_local)
    if args.json:
        print(json.dumps([asdict(f) for f in findings], ensure_ascii=False, indent=1))
        return
    if not findings:
        print("후보 없음")
        return
    for f in findings:
        where = f"{f.line}행" if f.line else "문서"
        q = " [인용문 안: 표기·띄어쓰기만 고치고 낱말 바꾸기는 확인 항목으로]" if f.in_quote else ""
        c = f" ×{f.count}" if f.count > 1 else ""
        print(f"{where} [{f.level}] {f.kind}: {f.found!r}{c} → {f.suggest} ({f.basis}){q}")
    counts = {lv: sum(f.level == lv for f in findings) for lv in ("높음", "확인", "통일", "권장")}
    print(f"\n후보 {len(findings)}개 (" + ", ".join(f"{k} {v}" for k, v in counts.items()) + ")")


if __name__ == "__main__":
    main()
