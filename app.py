from io import BytesIO
from pathlib import Path
from textwrap import wrap

import pandas as pd
import plotly.express as px
import streamlit as st
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, PercentFormatter

st.set_page_config(page_title='K–12 AI Policy Evidence Lab', layout='wide', initial_sidebar_state='auto')
st.markdown(
    """
    <style>
    .st-key-pdf-only-charts [data-testid="stElementToolbar"] {
        display: none;
    }
    @media (max-width: 768px) {
        [data-testid="stMainBlockContainer"] {
            padding-inline: clamp(0.75rem, 4vw, 1.5rem);
        }
        [data-testid="stMainBlockContainer"] h1 {
            font-size: clamp(1.8rem, 6vw, 2.5rem);
            overflow-wrap: anywhere;
        }
        [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] {
            flex-direction: column;
        }
        [data-testid="stMainBlockContainer"] :is([data-testid="stColumn"], [data-testid="column"]) {
            flex: 1 1 auto;
            width: 100%;
            min-width: 0;
        }
        [data-testid="stTabs"] [role="tablist"] {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.25rem;
        }
        [data-testid="stTabs"] [role="tab"] {
            min-height: 44px;
            padding: 0.25rem 0.5rem;
            white-space: normal;
            text-align: center;
        }
        [data-testid="stTabs"] [role="tab"][aria-selected="true"] {
            box-shadow: inset 0 -2px currentColor;
        }
        [data-testid="stTabs"] [data-baseweb="tab-highlight"] {
            display: none;
        }
        [data-testid="stSidebar"] {
            max-width: 100vw;
        }
        [data-testid="stDownloadButton"] button {
            width: 100%;
            min-height: 44px;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title('K–12 AI Policy Evidence Lab')

st.subheader('Key terms')
stakeholder_column, stance_column, aspect_column = st.columns(3)
with stakeholder_column:
    st.markdown(
        '**Stakeholder**  \n'
        'A stakeholder is the person or group represented by an entry, such as a teacher, '
        'student, parent, administrator, or member of the general public.'
    )
with stance_column:
    st.markdown(
        '**Macro stance**  \n'
        'A macro stance is the entry’s broad position on AI in education, such as supportive, '
        'restrictive, skeptical, or in favor of safeguards and shared governance.'
    )
with aspect_column:
    st.markdown(
        '**Policy aspect**  \n'
        'A policy aspect is the specific issue or policy area discussed in an entry, such as '
        'academic integrity, student data privacy, AI literacy, or equitable access.'
    )
st.caption(
    'These labels describe the coded source entries. An entry may discuss a policy aspect '
    'and express a stance at the same time.'
)

MACRO_STANCE_DEFINITIONS = {
    'Anti-Detector / Due Process Advocate': (
        'Calls for safeguards against AI-based accusations or monitoring. For example, '
        'a school should review a student’s drafts and give them a chance to respond before imposing a penalty.'
    ),
    'Critical / Policy Vacuum & Inconsistency': (
        'Criticizes missing, unclear, or unevenly enforced AI rules. For example, '
        'one teacher allows AI brainstorming while another punishes it.'
    ),
    'Integrationist / Socratic Intellectual Engagement': (
        'Supports using AI to guide students’ thinking. For example, '
        'an AI tutor asks students to explain their reasoning or offers a hint before giving an answer.'
    ),
    'Pro-Integration / Permissive': (
        'Favors allowing and teaching appropriate uses of AI in school, '
        'such as brainstorming, translation, or practicing how to check AI-generated answers.'
    ),
    'Prohibitionist / Restrictive': (
        'Favors banning or tightly limiting certain uses of AI. For example, '
        'a district might block student-facing chatbots in elementary grades.'
    ),
    'Regulatory / Collaborative Governance': (
        'Favors developing clear AI rules with input from the school community. '
        'For example, students and teachers could work together to set classroom expectations for AI use.'
    ),
    'Regulatory / Guardrails-First': (
        'Supports allowing AI once safeguards are in place, such as student privacy protections, '
        'a review of AI tools before adoption, or clear rules for permitted use.'
    ),
    'Regulatory / Labor Protection & Worker Voice': (
        'Prioritizes educators’ say in how AI is used and protects their workload and professional judgment. '
        'For example, teachers should have a say in adoption and retain final judgment over grades.'
    ),
    'Skeptical / Ambivalent': (
        'Expresses doubt or mixed feelings about AI in schools. For example, '
        'someone might see value in lesson planning while worrying about students relying on AI for assignments.'
    ),
}

STANCE_LEGEND_LABELS = {
    'Anti-Detector / Due Process Advocate': 'Due process',
    'Critical / Policy Vacuum & Inconsistency': 'Policy inconsistency',
    'Integrationist / Socratic Intellectual Engagement': 'Socratic learning',
    'Pro-Integration / Permissive': 'Permissive',
    'Prohibitionist / Restrictive': 'Restrictive',
    'Regulatory / Collaborative Governance': 'Shared governance',
    'Regulatory / Guardrails-First': 'Guardrails first',
    'Regulatory / Labor Protection & Worker Voice': 'Educator voice',
    'Skeptical / Ambivalent': 'Skeptical',
}
STANCE_CHART_COLORS = dict(zip(STANCE_LEGEND_LABELS.values(), px.colors.qualitative.Plotly))

VALENCE_DEFINITION = (
    'How negative or positive the emotional tone is. Scores range from −1 (very negative) '
    'through 0 (neutral or analytical) to +1 (very positive).'
)
AROUSAL_DEFINITION = (
    'How intense or urgent the emotion is. Scores range from 0 (calm or low intensity) '
    'to 1 (high intensity or strong urgency).'
)
STAKEHOLDER_DEFINITION = (
    'Whose perspective the entry represents. The five groups are Teachers/Educators, '
    'Parents, Students, School Administration, and General Public.'
)

PLATFORM_GROUPS = {
    'EdSurge': 'EdSurge & EdWeek',
    'EdWeek': 'EdSurge & EdWeek',
    'YouTube': 'YouTube broadcasts & comments',
    'YouTube Comments': 'YouTube broadcasts & comments',
}

GOVERNANCE_PILLARS = {
    'District guardrails': (
        'Review vendor contracts for student privacy and data use, clarify when families can opt in, '
        'and involve educators in decisions that affect their work.'
    ),
    'Classroom scaffolding': (
        'Use AI tutors that ask questions or give hints, support multilingual learners, and teach students '
        'to check AI outputs for errors and bias. Set clear, age-appropriate limits and disclosure rules.'
    ),
    'Authentic assessment': (
        'Use oral explanations, in-class writing, whiteboard problem solving, or draft portfolios to see how '
        'students reason. Keep educators responsible for grading decisions.'
    ),
}


def show_chart(figure):
    figure.update_layout(
        margin=dict(l=0, r=12, t=12, b=0),
        legend=dict(orientation='h', title_text='', y=-0.2, yanchor='top'),
    )
    st.plotly_chart(
        figure,
        use_container_width=True,
        config={'responsive': True, 'scrollZoom': False, 'displayModeBar': False},
    )


def show_storytelling_charts(entries):
    summary = (
        entries.assign(positive=entries['valence'].gt(0).where(entries['valence'].notna()))
        .groupby('macro_stance', dropna=False)
        .agg(entries=('master_id', 'size'), mean_valence=('valence', 'mean'),
             mean_arousal=('arousal', 'mean'), positive_share=('positive', 'mean'))
        .reset_index()
    )
    summary['share'] = summary['entries'] / len(entries)
    summary['stance'] = summary['macro_stance'].replace(STANCE_LEGEND_LABELS).fillna('Unspecified')
    summary['macro_stance'] = summary['macro_stance'].fillna('Unspecified')
    summary['tone'] = summary['mean_valence'].map(
        lambda value: 'Negative' if value < 0 else 'Positive' if value > 0 else 'Neutral'
    )
    labels = {
        'macro_stance': 'Macro stance', 'mean_valence': 'Mean valence',
        'mean_arousal': 'Mean arousal', 'entries': 'Matching entries',
        'share': 'Share of matching entries', 'positive_share': 'Entries with positive valence',
    }
    st.caption('Values update with the sidebar filters. The sentiment and intensity charts use the dataset’s macro stance labels.')
    sentiment, intensity = st.columns(2)
    with sentiment:
        st.subheader('Emotional tone by macro stance')
        st.caption('Bars show the average valence. Negative values fall left of zero and positive values fall right.')
        scored = summary.dropna(subset=['mean_valence']).sort_values('mean_valence')
        chart = px.bar(
            scored, x='mean_valence', y='stance', color='tone', orientation='h',
            height=max(340, 36 * len(scored) + 110),
            color_discrete_map={'Negative': '#B83236', 'Positive': '#23754E', 'Neutral': '#667085'},
            hover_name='macro_stance',
            hover_data={'tone': False, 'stance': False, 'mean_valence': ':+.2f',
                        'entries': True, 'positive_share': ':.0%'},
            labels=labels,
        )
        chart.update_layout(showlegend=False)
        chart.update_xaxes(zeroline=True, zerolinewidth=2, zerolinecolor='#667085', nticks=5)
        chart.update_yaxes(title_text=None, categoryorder='array', categoryarray=scored['stance'].tolist())
        show_chart(chart)
    with intensity:
        st.subheader('Discussion volume and emotional intensity')
        st.caption(
            'The x-axis shows the percentage of matching entries in each macro stance. Bubbles farther right '
            'represent more common stances. Larger bubbles represent more matching entries. '
            'Higher bubbles show greater average emotional intensity.'
        )
        chart = px.scatter(
            summary.dropna(subset=['mean_arousal']), x='share', y='mean_arousal', size='entries',
            color='stance', color_discrete_map=STANCE_CHART_COLORS, size_max=44, height=460,
            hover_name='macro_stance',
            hover_data={'stance': False, 'share': ':.1%', 'mean_arousal': ':.2f',
                        'mean_valence': ':+.2f', 'entries': True},
            labels=labels,
        )
        chart.update_xaxes(tickformat='.0%', nticks=5)
        chart.update_yaxes(tickformat='.2f')
        show_chart(chart)

    st.subheader('Where the evidence comes from')
    st.caption('Larger tiles represent more matching entries. Select a tile to focus on that source.')
    platforms = (
        entries['platform'].fillna('Unspecified').replace(PLATFORM_GROUPS)
        .value_counts().rename_axis('platform').reset_index(name='entries')
    )
    chart = px.treemap(
        platforms, path=[px.Constant('All matching entries'), 'platform'], values='entries',
        color='platform', color_discrete_sequence=px.colors.qualitative.Plotly, height=400,
    )
    chart.update_traces(
        textinfo='label+value+percent root',
        hovertemplate='<b>%{label}</b><br>%{value:,} entries<br>%{percentRoot:.1%} of matching entries<extra></extra>',
    )
    show_chart(chart)


def show_governance_roadmap():
    st.subheader('Three-pillar district governance roadmap')
    st.caption('A proposed framework from the storytelling layout. Choose a pillar to explore examples.')
    pillar = st.selectbox('Governance pillar', list(GOVERNANCE_PILLARS))
    st.write(GOVERNANCE_PILLARS[pillar])
    with st.expander('Due process across all three pillars'):
        st.write(
            'Give students a chance to respond to misconduct allegations. Review independent evidence such '
            'as drafts or version history before making a disciplinary decision.'
        )
    with st.expander('Policy pitfalls to address'):
        st.write(
            'The roadmap recommends avoiding blanket bans and publishing clear district rules so '
            'expectations and enforcement are consistent across classrooms.'
        )


def figure_pdf(figure):
    output = BytesIO()
    figure.savefig(output, format='pdf')
    return output.getvalue()


def download_chart_pdf(data, file_name):
    st.download_button(
        'Download as a PDF', data, file_name, 'application/pdf', key=file_name, on_click='ignore',
    )


@st.cache_data
def stance_chart_pdf(shares, colors):
    figure = Figure(figsize=(11.7, 7), layout='constrained')
    axes = figure.subplots()
    left = [0.0] * len(shares.index)
    for stance, color in colors:
        values = shares[stance]
        axes.barh(shares.index, values, left=left, color=color, label=stance)
        left = [start + value for start, value in zip(left, values)]
    axes.invert_yaxis()
    axes.set(xlim=(0, 1), xlabel='Share of entries', title='Policy stances by stakeholder')
    axes.xaxis.set_major_formatter(PercentFormatter(xmax=1))
    axes.legend(loc='upper center', bbox_to_anchor=(0.5, -0.14), ncols=2, frameon=False)
    return figure_pdf(figure)


@st.cache_data
def topic_chart_pdf(topics, color):
    figure = Figure(figsize=(11.7, max(4, len(topics) * 0.45 + 1)), layout='constrained')
    axes = figure.subplots()
    labels = ['\n'.join(wrap(aspect, width=48)) for aspect in topics['aspect']]
    axes.barh(labels, topics['count'], color=color)
    axes.invert_yaxis()
    axes.set(xlabel='Entries', title='Policy aspects mentioned')
    axes.xaxis.set_major_locator(MaxNLocator(integer=True))
    return figure_pdf(figure)


@st.cache_data
def tone_chart_pdf(entries, colors):
    figure = Figure(figsize=(9, 6), layout='constrained')
    axes = figure.subplots()
    for group, points in entries.groupby('stakeholder_group', sort=False):
        axes.scatter(points['valence'], points['arousal'], color=colors[group], alpha=.65, label=group)
    axes.set(xlabel='Valence', ylabel='Arousal', title='Emotional tone')
    axes.legend(loc='upper center', bbox_to_anchor=(0.5, -0.12), ncols=2, frameon=False)
    return figure_pdf(figure)

@st.cache_data
def load_data():
    d = pd.read_csv(Path(__file__).with_name('master_k12_ai_combined_dataset.csv'))
    d['date'] = pd.to_datetime(d['date'], errors='coerce')
    for col in ['valence', 'arousal']:
        d[col] = pd.to_numeric(d[col], errors='coerce')
    return d

df = load_data()
st.sidebar.header('Filter entries')
stakeholder_groups = sorted(df['stakeholder_group'].dropna().unique())
selected_groups = st.sidebar.multiselect(
    'Stakeholder group', stakeholder_groups, default=stakeholder_groups, help=STAKEHOLDER_DEFINITION,
)
selected_aspects = st.sidebar.multiselect('Policy aspect', sorted(df['policy_aspect'].dropna().unique()))
selected_stances = st.sidebar.multiselect(
    'Macro stance', sorted(df['macro_stance'].dropna().unique()),
    help='The broad position expressed in an entry. See the stance definitions in Overview.',
)
search = st.sidebar.text_input('Search summaries and quotes')
f = df[df['stakeholder_group'].isin(selected_groups)].copy()
if selected_aspects:
    f = f[f['policy_aspect'].isin(selected_aspects)]
if selected_stances:
    f = f[f['macro_stance'].isin(selected_stances)]
if search:
    f = f[f['summary_or_quote'].fillna('').str.contains(search, case=False, regex=False)]

if not f.empty:
    n1, n2, n3 = st.columns(3)
    n1.metric('Matching entries', f'{len(f):,}')
    n2.metric('Mean valence', f'{f.valence.mean():.2f}', help=f'{VALENCE_DEFINITION} Mean is the average across matching entries.')
    n3.metric('Mean arousal', f'{f.arousal.mean():.2f}', help=f'{AROUSAL_DEFINITION} Mean is the average across matching entries.')

overview, evidence, policy, methods, research = st.tabs([
    'Overview', 'Explore evidence', 'Policy design studio', 'Methods & limitations', 'Supporting research',
])

with research:
    st.markdown(Path(__file__).with_name('supporting_research.md').read_text(encoding='utf-8'))

if f.empty:
    st.warning('No entries match the current filters.')
    st.stop()

with overview:
    st.subheader('Policy stances by stakeholder')
    with st.expander('What do the macro stance labels mean?'):
        st.write('A macro stance is the broad position expressed in an entry. The policy aspect is the specific issue being discussed.')
        for label, definition in MACRO_STANCE_DEFINITIONS.items():
            st.markdown(f'**{label}** ({STANCE_LEGEND_LABELS[label]} in the chart). {definition}')
        st.caption('Definitions draw on the dataset labels and the K–12 AI Policy Executive Briefing and District Guide.')
    counts = f.groupby(['stakeholder_group', 'macro_stance']).size().reset_index(name='count')
    counts['share'] = counts['count'] / counts.groupby('stakeholder_group')['count'].transform('sum')
    counts['chart_stance'] = counts['macro_stance'].replace(STANCE_LEGEND_LABELS)
    counts['chart_group'] = counts['stakeholder_group'].map(lambda label: '<br>'.join(wrap(label, width=15)))
    fig = px.bar(
        counts, x='share', y='chart_group', color='chart_stance', orientation='h',
        barmode='stack', height=420, color_discrete_map=STANCE_CHART_COLORS,
        hover_data={'chart_group': False, 'chart_stance': False, 'macro_stance': True, 'stakeholder_group': True, 'count': True},
        labels={'share': 'Share of entries', 'stakeholder_group': 'Stakeholder', 'macro_stance': 'Macro stance'},
    )
    fig.update_xaxes(tickformat='.0%', nticks=5)
    fig.update_yaxes(title_text=None, autorange='reversed', categoryorder='array', categoryarray=counts['chart_group'].unique())
    shares = counts.pivot(index='stakeholder_group', columns='chart_stance', values='share').fillna(0)
    download_chart_pdf(
        stance_chart_pdf(shares, [(trace.name, trace.marker.color) for trace in fig.data]),
        'policy-stances-by-stakeholder.pdf',
    )
    show_chart(fig)
    show_storytelling_charts(f)
    show_governance_roadmap()
    with st.container(key='pdf-only-charts'):
        topics, tone = st.columns(2)
        with topics:
            st.subheader('Policy aspects mentioned')
            topic_counts = f['policy_aspect'].value_counts().head(15).reset_index()
            topic_counts.columns = ['aspect', 'count']
            topic_counts['chart_aspect'] = topic_counts['aspect'].map(lambda label: '<br>'.join(wrap(label, width=20)))
            topic_color = px.colors.qualitative.Plotly[0]
            fig = px.bar(
                topic_counts, x='count', y='chart_aspect', orientation='h',
                height=max(240, len(topic_counts) * 54 + 56),
                color_discrete_sequence=[topic_color],
                hover_data={'chart_aspect': False, 'aspect': True},
                labels={'aspect': 'Policy aspect', 'count': 'Entries'},
            )
            fig.update_yaxes(title_text=None, categoryorder='total ascending')
            download_chart_pdf(topic_chart_pdf(topic_counts, topic_color), 'policy-aspects.pdf')
            show_chart(fig)
        with tone:
            st.subheader('Emotional tone')
            st.caption('Valence shows how positive or negative the tone is. Arousal shows how intense it is.')
            group_colors = dict(zip(sorted(df['stakeholder_group'].dropna().unique()), px.colors.qualitative.Plotly))
            fig = px.scatter(
                f, x='valence', y='arousal', color='stakeholder_group', color_discrete_map=group_colors,
                hover_data=['master_id', 'policy_aspect', 'macro_stance'], opacity=.65, height=420,
            )
            download_chart_pdf(tone_chart_pdf(f[['stakeholder_group', 'valence', 'arousal']], group_colors), 'emotional-tone.pdf')
            show_chart(fig)
    st.info('Percentages describe entries in the filtered corpus, not percentages of U.S. teachers, students, or parents.')
with evidence:
    st.subheader('Searchable source evidence')
    st.caption('Some source URLs or excerpts may be synthetic or adapted. Do not present them as verified quotations without checking provenance.')
    show_cols = [
        'master_id', 'date', 'source_modality', 'stakeholder_group', 'policy_aspect',
        'macro_stance', 'primary_emotion', 'valence', 'arousal', 'summary_or_quote',
        'key_context_or_rationale', 'source_url',
    ]
    sorted_evidence = f[show_cols].sort_values('date', ascending=False)
    with st.expander('Read one entry at a time'):
        entries = sorted_evidence.set_index('master_id')
        entry_id = st.selectbox('Evidence entry', entries.index)
        entry = entries.loc[entry_id]
        st.write(entry['policy_aspect'])
        st.caption(f"{entry['stakeholder_group']} · {entry['macro_stance']}")
        st.write(entry['summary_or_quote'])
        st.write(entry['key_context_or_rationale'])
        if pd.notna(entry['source_url']):
            st.link_button('Open source', entry['source_url'])
    st.dataframe(sorted_evidence,use_container_width=True,hide_index=True,column_config={'source_url':st.column_config.LinkColumn('Source URL')})
    st.download_button('Export filtered entries (CSV)',f[show_cols].to_csv(index=False).encode('utf-8'),'filtered_evidence.csv','text/csv')
with policy:
    st.subheader('Draft policy provision explorer')
    st.caption('These are proposed examples, not findings or validated preferences of the sampled stakeholders.')
    proposals={
        'Academic integrity': 'Assignments should state permitted AI uses and disclosure requirements.',
        'Student data privacy': 'District-approved AI tools must undergo privacy and security review before use with student data.',
        'AI literacy': 'Students should receive age-appropriate instruction on AI limitations, bias, and verification.',
        'Fairness in enforcement': 'AI-detector output alone must not establish academic misconduct.',
        'Equitable access': 'Schools should provide equitable access to approved learning tools and alternatives.'
    }
    chosen=st.multiselect('Select provisions to include in a draft',list(proposals))
    if chosen:
        draft='# Draft K–12 AI Policy Provisions\n\n'+'\n\n'.join(f'## {name}\n{proposals[name]}' for name in chosen)
        st.markdown(draft)
    st.warning('Before connecting proposals to evidence, add human-reviewed topic/request coding and document counterarguments and uncertainty.')
with methods:
    st.markdown(f'''### What this app measures
- **Macro stance** is the broad position assigned to an entry in the dataset. An entry can express ideas that fit more than one stance. See Overview for all nine definitions.
- **Valence.** {VALENCE_DEFINITION}
- **Arousal.** {AROUSAL_DEFINITION} For example, an urgent complaint about a false AI-detector accusation can have negative valence and high arousal.
- **Policy aspects**: labels already in the CSV, not a new independent topic model.
''')
    st.markdown(f'''### Stakeholder groups
{STAKEHOLDER_DEFINITION} The dashboard’s **General Public** label corresponds to **Technologists / Public** in the briefing.
''')
    stakeholder_counts = df['stakeholder_group'].value_counts()
    group_lines = [
        f'- **{group}** · {count:,} entries ({count / len(df):.1%})'
        for group, count in stakeholder_counts.items()
    ]
    st.markdown('\n'.join(group_lines))
    st.caption(f'Shares are based on all {len(df):,} dataset entries. Definitions are adapted from the K–12 AI Policy Executive Briefing and District Guide.')

    st.markdown('''### Important limitations
- The corpus is not a probability sample of U.S. public opinion.
- Multiple entries may come from the same speaker, event, or thread.
- Check summaries and quotes against their original sources before citing them.
- Check the quality and consistency of stakeholder, stance, and emotion labels.
- A topic mention does not establish support for a specific policy.
''')
