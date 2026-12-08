# 보상 포지션 진단기 — AI기반 People Analytics 기말 개인프로젝트 (U2025008 김지희)
# 모형: 분수 로짓(구간), 국민연금 가입 사업장 내역 2025.6~2026.6 패널, 법인 사업장 43,655곳
import json, math, pathlib
import numpy as np, pandas as pd, streamlit as st

HERE = pathlib.Path(__file__).parent
st.set_page_config(page_title='보상 포지션 진단기', page_icon='📊', layout='wide')

@st.cache_data
def load():
    ind = pd.read_csv(HERE/'industry.csv', dtype={'업종': str}, encoding='utf-8-sig')
    m = json.load(open(HERE/'model.json', encoding='utf-8'))
    return ind, m
ind, M = load()
C = M['coef']['piecewise']
SIDO = {'11':'서울','26':'부산','27':'대구','28':'인천','29':'광주','30':'대전','31':'울산','36':'세종','41':'경기',
        '43':'충북','44':'충남','46':'전남','47':'경북','48':'경남','50':'제주','51':'강원','52':'전북'}

def monthly_rate(rel, size, age, ind_code, sido):
    l = math.log(rel)
    xb = (C['const'] + C['lo']*min(l,0) + C['hi']*max(l,0) + C['ln_size']*math.log(size)
          + C['age']*min(max(age,0),60) + C['hire_rate']*M['ref']['hire_mean']
          + C.get(f'ind_{ind_code}', 0.0) + C.get(f'sido_{sido}', 0.0))
    return 1/(1+math.exp(-xb))

def percentile(rel, row):
    qs = row[[f'q{p}' for p in range(0,101,5)]].values.astype(float)
    return float(np.interp(rel, qs, np.arange(0,101,5)))

def won(v):
    return f'{v/10000:,.2f}억 원' if abs(v) >= 10000 else f'{v:,.0f}만 원'

st.title('보상 포지션 진단기')
st.caption('우리 회사 임금이 같은 업종 안에서 어디쯤인지, 그리고 임금을 올리면 인력 유출이 얼마나 줄어들 것으로 예상되는지 계산합니다.')
st.success('**분석 결과 한 줄 요약** · 업계보다 임금이 낮을수록 사람이 더 많이 떠납니다. 하지만 전 직원 일괄 인상으로 줄어드는 이직비용은 추가 인건비보다 작은 경우가 많습니다. 아래에서 우리 회사의 손익분기 인상률을 확인해 보세요.')
with st.expander('사용법 (3단계)', expanded=False):
    st.markdown('1. 왼쪽 메뉴 **1. 우리 회사 정보**에 업종, 지역, 직원 수, 월평균 임금, 업력을 입력합니다.\n'
                '2. **2. 인상 시나리오**에서 우리 회사 인상률과 업계 예상 인상률, 이직자 1인당 대체비용을 정합니다.\n'
                '3. ①에서 업계 내 위치를, ②에서 연간 효과를, ③에서 인상률별 손익분기 지점을 확인합니다.\n\n'
                '상대임금은 업계도 함께 오른다는 점을 반영해 **두 인상률의 차이**만큼만 움직입니다.')

with st.sidebar:
    st.header('1. 우리 회사 정보')
    ind['label'] = ind['업종명'] + ' (' + ind['업종'] + ')'
    lab = st.selectbox('업종 (국민연금 6자리 업종코드)', ind.sort_values('업종명')['label'], help='업종명을 입력해 검색할 수 있습니다.')
    row = ind[ind['label']==lab].iloc[0]
    sido = st.selectbox('지역(시도)', list(SIDO), format_func=lambda c: SIDO[c], index=list(SIDO).index('11'))
    size = st.number_input('직원 수(명)', min_value=30, max_value=50000, value=120, step=10)
    wage = st.number_input('직원 월평균 임금(만원, 세전)', min_value=100, max_value=2000, value=int(round(row['median_wage']/1e4)), step=10)
    age = st.number_input('업력(년)', min_value=0, max_value=60, value=15)
    st.header('2. 인상 시나리오')
    raise_pct = st.slider('우리 회사 인상률(%)', 0.0, 10.0, 5.0, 0.5)
    mkt_pct = st.slider('업계 예상 인상률(%)', 0.0, 10.0, 3.0, 0.5, help='업계 중앙값도 함께 오르므로, 상대임금은 두 인상률의 차이만큼 움직입니다.')
    repl = st.number_input('이직자 1인당 대체비용(만원)', min_value=0, max_value=20000, value=1000, step=100,
                           help='채용·교육·생산성 손실을 합친 자사 기준 금액을 입력하세요. 기본값 1,000만원은 계산용 예시이며 근거 있는 수치가 아닙니다.')

med = row['median_wage']/1e4
rel0 = wage/med
rel1 = rel0*(1+raise_pct/100)/(1+mkt_pct/100)
r0 = monthly_rate(rel0, size, age, row['업종'], sido); r1 = monthly_rate(rel1, size, age, row['업종'], sido)
leave0, leave1 = r0*12*size, r1*12*size
cost = size*wage*raise_pct/100*12            # 추가 인건비(만원/년, 기본급 기준)
saved = (leave0-leave1)*repl

st.subheader('① 우리 회사의 보상 포지션')
c1,c2,c3 = st.columns(3)
c1.metric('상대임금', f'{rel0:.2f}', help='업종 중앙값 대비 비율. 1.00 = 업종 중앙값과 같음')
c2.metric('업종 내 백분위', f'{percentile(rel0,row):.0f}%', help=f'같은 업종 법인 {int(row["n"])}곳 중 위치 (100%에 가까울수록 높음)')
c3.metric('업종 중앙값 임금', f'{med:,.0f}만 원', help='국민연금 고지금액으로 역산한 추정 월평균')

st.subheader('② 예상 인력 유출과 인상 효과 (연간)')
c1,c2 = st.columns(2)
c1.metric('현재 예상 유출(연간)', f'{leave0:,.1f}명', help=f'예상 월 유출률 {r0*100:.2f}% × 12개월 × 직원 수')
c2.metric('인상 후 예상 유출(연간)', f'{leave1:,.1f}명', f'{leave1-leave0:+.1f}명' if abs(leave1-leave0)>=0.05 else None, delta_color='inverse')
c3,c4,c5 = st.columns(3)
c3.metric('추가 인건비(연간)', won(cost), help='기본급 인상분만 계산(4대 보험 등 제외)')
c4.metric('줄어든 대체비용(연간)', won(saved))
c5.metric('순효과', won(saved-cost), help='줄어든 대체비용 − 추가 인건비. 음수면 이직비용 절감만으로는 인상 비용이 회수되지 않음')
if raise_pct <= mkt_pct:
    st.caption('우리 회사 인상률이 업계 예상 인상률 이하이면 상대임금이 오르지 않아 유출 감소 효과가 나타나지 않습니다.')

st.subheader('③ 인상률별 비교')
grid = np.arange(0, 10.5, 0.5)
rows = []
for p in grid:
    rr = rel0*(1+p/100)/(1+mkt_pct/100); lv = monthly_rate(rr, size, age, row['업종'], sido)*12*size
    rows.append({'인상률(%)': p, '상대임금': round(rr,2), '예상 유출(명)': round(lv,1),
                 '추가 인건비(만원)': round(size*wage*p/100*12), '줄어든 대체비용(만원)': round((leave0-lv)*repl if p>=0 else 0)})
tab = pd.DataFrame(rows)
tab['줄어든 대체비용(만원)'] = ((tab['예상 유출(명)'].iloc[0]-tab['예상 유출(명)'])*repl).round()
st.line_chart((tab.set_index('인상률(%)')[['추가 인건비(만원)','줄어든 대체비용(만원)']]/10000).rename(columns=lambda c: c.replace('(만원)','(억 원)')), y_label='억 원', x_label='우리 회사 인상률(%)')
be = tab[tab['줄어든 대체비용(만원)']>=tab['추가 인건비(만원)']]
st.write('두 선이 만나는 지점이 손익분기 인상률입니다. ' + ('현재 입력값에서는 인상으로 줄어드는 대체비용이 추가 인건비를 넘는 구간이 0% 이후에 없습니다.' if be['인상률(%)'].max()<=0 else f'현재 입력값에서 대체비용 절감이 추가 인건비 이상인 최대 인상률은 {be["인상률(%)"].max():.1f}%입니다.'))
with st.expander('표로 보기'):
    st.dataframe(tab, hide_index=True, width='stretch')

st.subheader('읽을 때 주의할 점')
st.info(
    '- 예측은 국민연금 가입 사업장 내역(2025.6~2026.6, 법인·가입자 30명 이상 43,655곳)으로 추정한 평균적인 관계이며, 특정 회사의 미래를 보장하지 않습니다.\n'
    '- 유출은 국민연금 상실가입자 기준이라 자발적 이직 외에 정년퇴직·해고·전출이 섞여 있습니다.\n'
    '- 평균임금이 높은 회사는 근속이 긴 직원이 많아 원래 이직이 적을 수 있어, 업계 중앙값 위쪽의 효과는 실제보다 크게 보일 수 있습니다.\n'
    '- 임금은 국민연금 고지금액으로 역산한 추정치(기준소득월액 상한 637만원)이며, 추가 인건비는 기본급 인상분만 계산했습니다.\n'
    '- 분석에는 AI(Claude)를 보조 도구로 활용했고, 수치는 코드 실행으로 재계산해 확인했습니다.')
st.caption('AI기반 People Analytics 기말 개인프로젝트 · U2025008 김지희 · 자료: 공공데이터포털 국민연금공단 「국민연금 가입 사업장 내역」')
