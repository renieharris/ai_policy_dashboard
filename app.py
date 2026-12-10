from html import escape
from io import BytesIO
from pathlib import Path
from random import Random
from statistics import quantiles
from textwrap import wrap

import pandas as pd
import plotly.express as px
import streamlit as st
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

st.set_page_config(page_title='K–12 AI Policy Evidence Lab', layout='wide', initial_sidebar_state='auto')
st.html(
    """
    <style>
    [data-testid="stMainBlockContainer"] {
        padding-top: 4rem;
    }
    .st-key-dashboard-intro {
        gap: 0.5rem;
    }
    .st-key-dashboard-intro :is(h1, h3) {
        padding-block: 0;
    }
    .st-key-dashboard-intro h1 {
        margin-bottom: 0.5rem;
    }
    .source-tiles {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(min(100%, 10rem), 1fr));
        gap: 0.75rem;
    }
    .source-tile {
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
        padding: 0.85rem;
        border: 1px solid color-mix(in srgb, currentColor 24%, transparent);
        border-radius: 0.5rem;
    }
    .source-tile strong {
        font-size: 1.125rem;
        line-height: 1.25;
        overflow-wrap: anywhere;
    }
    .source-tile .source-count {
        margin-top: auto;
        font-size: 0.875rem;
    }
    .source-share {
        height: 0.375rem;
        border-radius: 1rem;
        background: color-mix(in srgb, currentColor 18%, transparent);
    }
    .source-share span {
        display: block;
        height: 100%;
        border-radius: inherit;
        background: currentColor;
    }
    @media (max-width: 768px), (hover: none) and (pointer: coarse) {
        .st-key-stances-chart [data-testid="stElementToolbar"] {
            display: none;
        }
        [data-testid="stPlotlyChart"] .draglayer {
            touch-action: pan-y;
        }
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
    """
)
with st.container(key='dashboard-intro'):
    st.title('K–12 AI Policy Evidence Lab')
    st.subheader('Our mission')
    st.markdown(
        'The K–12 AI Policy Evidence Lab helps policymakers and the public understand how '
        'educators, students, families, and other stakeholders discuss AI in schools. Our goal '
        'is to inform policy decisions and public conversations about how schools use AI.\n\n'
        'Our dataset brings together comments and media posts about AI policy in K–12 schools. '
        'We collected entries from Reddit discussions, YouTube videos and comments, school board '
        'meetings, and education news outlets such as EdSurge and Education Week.\n\n'
        'We used AI-assisted collection and semantic scanning to find relevant material by '
        'meaning as well as keywords. The dashboard generates its graphs from the resulting '
        'dataset by grouping entries by stakeholder, topic, stance, or source, then calculating '
        'counts, percentages, and average scores for emotional tone and intensity. The graphs '
        'update as you change the filters. They describe the entries we collected and should be '
        'read as a snapshot of those discussions.'
    )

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
    'Due Process / Anti-Detector': 'Calls for fair review of AI-related accusations and safeguards against relying on automated AI detectors for discipline.',
    'Policy Inconsistency': 'Criticizes missing, unclear, changing, or unevenly enforced AI rules.',
    'Authentic Assessment': 'Favors assessment that makes students’ own reasoning visible, such as oral defenses, in-class work, and portfolios.',
    'Permissive Integration': 'Supports guided AI use in schools, such as tutoring, translation, and AI literacy.',
    'Restrictive Bans': 'Favors banning or tightly limiting certain uses of AI, such as blocking student-facing tools or restricting them by age.',
    'Guardrails and Governance': 'Emphasizes safeguards and oversight, including privacy, vendor review, educator input, and clear district rules.',
}

STANCE_LEGEND_LABELS = {
    'Due Process / Anti-Detector': 'Due process / Anti-detector',
    'Policy Inconsistency': 'Policy inconsistency',
    'Authentic Assessment': 'Authentic assessment',
    'Permissive Integration': 'Permissive integration',
    'Restrictive Bans': 'Restrictive bans',
    'Guardrails and Governance': 'Guardrails and governance',
}

ORIGINAL_STANCE_GROUPS = {
    'Anti-Detector / Due Process Advocate': 'Due Process / Anti-Detector',
    'Critical / Policy Vacuum & Inconsistency': 'Policy Inconsistency',
    'Integrationist / Socratic Intellectual Engagement': 'Permissive Integration',
    'Pro-Integration / Permissive': 'Permissive Integration',
    'Prohibitionist / Restrictive': 'Restrictive Bans',
    'Regulatory / Collaborative Governance': 'Guardrails and Governance',
    'Regulatory / Guardrails-First': 'Guardrails and Governance',
    'Regulatory / Labor Protection & Worker Voice': 'Guardrails and Governance',
    'Skeptical / Ambivalent': 'Guardrails and Governance',
}

STANCE_CHART_COLORS = dict(zip(STANCE_LEGEND_LABELS.values(), px.colors.qualitative.Plotly))

with st.expander('What do the macro stance labels mean?'):
    for label, definition in MACRO_STANCE_DEFINITIONS.items():
        st.markdown(f'**{label}** ({STANCE_LEGEND_LABELS[label]} in the chart). {definition}')
    st.caption('Definitions draw on the dataset labels and the K–12 AI Policy Executive Briefing and District Guide.')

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

def show_chart(figure):
    figure.update_layout(
        dragmode=False,
        margin=dict(l=0, r=12, t=12, b=0),
        legend=dict(orientation='h', title_text='', y=-0.2, yanchor='top'),
    )
    figure.update_xaxes(fixedrange=True)
    figure.update_yaxes(fixedrange=True)
    st.plotly_chart(
        figure,
        use_container_width=True,
        config={'responsive': True, 'scrollZoom': False, 'doubleClick': False, 'displayModeBar': False},
    )


POLICY_PROPOSALS = {
    'School Administration': {
        'District-wide AI governance': (
            'District AI Strategy & Governance',
            'The district will publish an AI acceptable-use policy, assign responsibility for its review, '
            'and update approved uses after consulting educators, students, and families each school year.',
        ),
        'Vendor review and student data': (
            'Student Data Sovereignty & Anti-Surveillance',
            'Before approving an AI tool, the district will document what student data it collects, '
            'how long it retains data, and whether the vendor can use it for model training.',
        ),
    },
    'Teachers/Educators': {
        'Educator oversight': (
            'Human-in-the-Loop & Educator Primacy',
            'AI may help draft feedback or instructional materials. Educators will review its output '
            'and retain responsibility for final grades and instructional decisions.',
        ),
        'Assessment that shows student reasoning': (
            'Oral Defense Assessment Policy',
            'For designated high-stakes assignments, teachers will offer an accessible way for students '
            'to show their reasoning, such as an oral explanation, in-class response, or annotated draft.',
        ),
    },
    'Parents': {
        'Family notice and data consent': (
            'Parental Rights & Data Consent',
            'Schools will tell families which AI tools students use, what data those tools collect, '
            'and how to ask questions or request an alternative. Schools will obtain consent where required.',
        ),
        'Age-appropriate classroom use': (
            'Early Childhood & Foundational Development',
            'Schools will set grade-specific limits for AI tools. In early grades, classroom use will '
            'prioritize teacher-led activities and protect time for foundational reading and writing.',
        ),
    },
    'Students': {
        'Fair review of suspected misuse': (
            'Restorative Honor Codes & Digital Conduct',
            'Schools will explain the concern to the student, review drafts or other independent evidence, '
            'and give the student a chance to respond before making an academic integrity decision.',
        ),
        'Student input on assignment rules': (
            'Student-Authored Academic Integrity Charter',
            'Teachers will state permitted AI uses and disclosure expectations for each assignment. '
            'Students will help review classroom examples and suggest clarifications.',
        ),
    },
    'General Public': {
        'AI literacy for all students': (
            'District-Wide AI Integration & Literacy',
            'The district will teach students to verify AI outputs, recognize bias, and disclose AI '
            'assistance. It will provide access to approved tools during school and offer alternatives.',
        ),
        'Strong assessment design': (
            'Cognitive Friction & Assessment Redesign',
            'Schools will design assignments that ask students to explain their choices and check their work, '
            'including when AI is allowed. Rubrics will assess the student’s reasoning and revisions.',
        ),
    },
}


def show_policy_builder(entries):
    proposals = POLICY_PROPOSALS
    st.subheader('Build a draft AI policy')
    st.caption(
        'These sample provisions draw on frequently mentioned issues in Overview and in each '
        'stakeholder group’s entries. Mention counts show how often an issue came up in the full dataset.'
    )
    groups = st.multiselect('Stakeholder groups to include', proposals, default=list(proposals))
    options = {
        f'{group} · {title}': (group, title, topic, wording)
        for group in groups
        for title, (topic, wording) in proposals[group].items()
    }
    def save_draft_provisions():
        remembered = st.session_state.get('draft_policy_preferences', [])
        selected = st.session_state['draft_policy_provisions']
        retained = [option for option in remembered if option not in options or option in selected]
        st.session_state['draft_policy_preferences'] = retained + [
            option for option in selected if option not in remembered
        ]

    remembered = st.session_state.get('draft_policy_preferences', [])
    st.session_state['draft_policy_provisions'] = [option for option in remembered if option in options]
    chosen = st.multiselect(
        'Select provisions to include in a draft', options,
        key='draft_policy_provisions', on_change=save_draft_provisions,
    )
    if not chosen:
        return

    counts = entries.groupby(['stakeholder_group', 'policy_aspect']).size()
    draft = ['### Draft K–12 AI policy provisions']
    for option in chosen:
        _, title, _, wording = options[option]
        draft.append(f'#### {title}\n\n{wording}')
    st.markdown('\n\n'.join(draft))

    with st.expander('Why these provisions are included'):
        for option in chosen:
            group, title, topic, _ = options[option]
            count = counts.get((group, topic), 0)
            st.markdown(f'- **{title}** draws on *{topic}* ({count} {group} entries).')
        st.caption('An issue can be mentioned by people who disagree about what schools should do.')


def show_research_findings():
    st.subheader('How stakeholders discuss K–12 AI policy')
    st.caption('Andrew Cai, Khonsu Buchanan, and Renie Harris · Emory University')
    st.markdown(
        'We examined how educators, families, students, administrators, and the public discuss AI '
        'policy in K–12 schools. We analyzed 350 entries from sources including YouTube, Reddit, '
        'and school board meetings. We grouped entries into six policy styles and used Word2Vec '
        'to estimate valence (emotional tone) and arousal (emotional intensity).'
    )
    st.caption('We summarize our full study in these figures. Use Overview to explore the dataset with filters.')

    figures = [
        ('01-source-distribution.jpg', 'Figure 1 · Data source platform distribution',
         'We collected 108 entries from Reddit and 102 from school board hearings, our two largest sources.'),
        ('02-stance-by-stakeholder.jpg', 'Figure 2 · Policy stances by stakeholder',
         'We found that guardrails stood out in discussions among administrators and parents. Teachers devoted a larger share of their '
         'entries to authentic assessment than other groups did, while students had the largest share of entries on due process and AI-detector protections.'),
        ('03-net-favorability.jpg', 'Figure 3 · Net favorability by policy style',
         'We found positive average valence for authentic assessment and permissive integration. '
         'Due process and AI-detector disputes, along with inconsistent or missing policies, had the most negative tone.'),
        ('04-valence-and-arousal.jpg', 'Figure 4 · Stakeholder valence and arousal',
         'We found positive average valence among administrators and teachers. Parents and students had negative average '
         'valence and higher average arousal than those two groups.'),
        ('05-volume-and-urgency.jpg', 'Figure 5 · Discussion volume and emotional urgency',
         'We found that permissive integration drew the most discussion. Due process and AI-detector disputes made up roughly '
         '12% of entries and had the highest average emotional intensity.'),
    ]
    figure_folder = Path(__file__).with_name('poster_figures')
    for filename, heading, takeaway in figures:
        st.subheader(heading)
        st.image(str(figure_folder / filename), width='stretch')
        st.markdown(takeaway)


def show_valence_by_policy_aspect(entries):
    st.subheader('Valence by policy aspects')
    st.caption(
        'Each dot shows the average valence of matching entries for an aspect used in the AI policy builder. '
        'Hover over a dot to see the number of scored entries.'
    )
    aspects = {aspect for provisions in POLICY_PROPOSALS.values() for aspect, _ in provisions.values()}
    scored = entries[entries['policy_aspect'].isin(aspects)].dropna(subset=['valence'])
    if scored.empty:
        st.info('No matching entries have valence scores for these policy aspects.')
        return

    summary = scored.groupby('policy_aspect', as_index=False).agg(
        mean_valence=('valence', 'mean'), scored_entries=('valence', 'size'),
    ).sort_values('mean_valence', ascending=False)
    chart = px.scatter(
        summary, x='mean_valence', y='policy_aspect', height=max(300, 48 * len(summary)),
        hover_data={'mean_valence': ':+.2f', 'scored_entries': True},
        labels={'mean_valence': 'Average valence', 'policy_aspect': 'Policy aspect',
                'scored_entries': 'Scored entries'},
    )
    chart.update_traces(marker_size=10)
    chart.update_xaxes(range=[-1.05, 1.05])
    chart.update_yaxes(
        title_text=None, autorange='reversed', tickvals=summary['policy_aspect'],
        ticktext=['<br>'.join(wrap(aspect, width=24)) for aspect in summary['policy_aspect']],
        automargin=True,
    )
    chart.add_vline(x=0, line_dash='dot', line_color='#667085', layer='below')
    show_chart(chart)


def show_core_variable_mapping(entries, stakeholder_groups):
    st.subheader('Core Variable Mapping')
    measure = st.radio('Compare stakeholder responses by', ['Valence', 'Arousal'], horizontal=True)
    score_column = measure.lower()
    score_label = {
        'valence': 'Valence (negative to positive)',
        'arousal': 'Arousal (calm to activated)',
    }[score_column]
    st.caption(
        'Each dot shows a stakeholder group’s average score for a policy category. Longer bars show '
        'more uncertainty about the average (95% confidence interval). Hover over a dot for the entry count.'
    )
    scored = entries.dropna(subset=[score_column])
    if scored.empty:
        st.info('No matching entries have scores for this measure.')
        return

    rng = Random(42)
    estimates = []
    for (stance, group), scores in scored.groupby(['macro_stance', 'stakeholder_group'])[score_column]:
        values = scores.tolist()
        count = len(values)
        mean = scores.mean()
        lower = upper = None
        if count > 1:
            bootstrap_means = [sum(rng.choices(values, k=count)) / count for _ in range(2000)]
            percentiles = quantiles(bootstrap_means, n=40, method='inclusive')
            lower, upper = mean - percentiles[0], percentiles[-1] - mean
        estimates.append({
            'category': STANCE_LEGEND_LABELS[stance],
            'stakeholder_group': group, 'mean': mean, 'entries': count,
            'ci_below': lower, 'ci_above': upper,
        })

    summary = pd.DataFrame(estimates)
    categories = list(STANCE_LEGEND_LABELS.values())
    chart = px.scatter(
        summary, x='category', y='mean', color='stakeholder_group', symbol='stakeholder_group',
        error_y='ci_above', error_y_minus='ci_below', height=520,
        category_orders={'category': categories, 'stakeholder_group': stakeholder_groups},
        color_discrete_map=dict(zip(stakeholder_groups, px.colors.qualitative.Plotly)),
        hover_data={'entries': True, 'mean': ':.2f', 'ci_below': False, 'ci_above': False},
        labels={'category': 'Policy category', 'mean': score_label, 'entries': 'Scored entries',
                'stakeholder_group': 'Stakeholder group'},
    )
    chart.update_layout(scattermode='group')
    chart.update_traces(marker_size=9, error_y_thickness=1.2)
    chart.update_xaxes(
        title_text=None, tickangle=0, tickvals=categories,
        ticktext=['<br>'.join(wrap(category, width=17)) for category in categories],
        automargin=True,
    )
    if score_column == 'valence':
        chart.add_hline(y=0, line_dash='dot', line_color='#667085', layer='below')
    show_chart(chart)


def show_storytelling_charts(entries, total_entries):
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
        st.subheader('Valence by macro stance')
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
        st.subheader('Discussion volume and arousal')
        st.caption(
            'The x-axis shows the percentage of matching entries in each macro stance. Bubbles farther right '
            'represent more common stances. Larger bubbles represent more matching entries. '
            'Higher bubbles show greater average arousal. '
            f'Hover over a bubble to see its matching entry count out of all {total_entries:,} entries.'
        )
        intensity_data = summary.dropna(subset=['mean_arousal']).assign(
            entry_count=summary['entries'].map(lambda count: f'{count:,} / {total_entries:,}')
        )
        chart = px.scatter(
            intensity_data, x='share', y='mean_arousal', size='entries',
            color='stance', color_discrete_map=STANCE_CHART_COLORS, size_max=44, height=460,
            hover_name='macro_stance',
            hover_data={'stance': False, 'share': ':.1%', 'mean_arousal': ':.2f',
                        'mean_valence': ':+.2f', 'entries': False, 'entry_count': True},
            labels={**labels, 'entry_count': 'Entries'},
        )
        chart.update_xaxes(tickformat='.0%', nticks=5)
        chart.update_yaxes(tickformat='.2f')
        show_chart(chart)

    st.subheader('Where the evidence comes from')
    st.caption('Each tile shows the source’s count and percentage of matching entries.')
    platforms = (
        entries['platform'].fillna('Unspecified').replace(PLATFORM_GROUPS)
        .value_counts()
    )
    tiles = []
    for platform, count in platforms.items():
        share = count / len(entries)
        entry_label = 'entry' if count == 1 else 'entries'
        tiles.append(
            f'<div class="source-tile" role="listitem"><strong>{escape(platform)}</strong>'
            f'<span class="source-count">{count:,} {entry_label} · {share:.1%}</span>'
            f'<div class="source-share" aria-hidden="true"><span style="width: {share:.4%}"></span></div></div>'
        )
    st.markdown(f'<div class="source-tiles" role="list">{"".join(tiles)}</div>', unsafe_allow_html=True)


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


def group_macro_stances(entries):
    original = entries['macro_stance']
    aspect = entries['policy_aspect'].fillna('')
    grouped = original.replace(ORIGINAL_STANCE_GROUPS)
    mixed = original.eq('Skeptical / Ambivalent')
    mixed_topics = {
        'Permissive Integration': r'workforce|prompt engineering|prompt decomposition|remediation|socratic|differentiated|individualized|open access|open-source AI access|historical document synthesis',
        'Restrictive Bans': r'district bans|network filters|screen-time limits|device hygiene|analog pedagogy protection',
        'Policy Inconsistency': r'policy vacuum|hypocrisy|policy inaction|policy reversal|dual standards|policy inconsistency',
        'Due Process / Anti-Detector': r'detector|grading glitches.*appeals|predictive disciplinary',
    }
    for category, pattern in mixed_topics.items():
        grouped.loc[mixed & aspect.str.contains(pattern, case=False, regex=True)] = category

    assessment = aspect.str.contains(
        r'assessment redesign|authentic assessment|assessment adaptation|process-based portfolio|'
        r'oral defense|viva voce|whiteboard problem solving|handwritten exam|in-class writing|'
        r'blue books|human (?:grading|evaluation)',
        case=False, regex=True,
    )
    grouped.loc[assessment] = 'Authentic Assessment'
    return grouped


@st.cache_data
def load_data():
    d = pd.read_csv(Path(__file__).with_name('master_k12_ai_combined_dataset.csv'))
    d['date'] = pd.to_datetime(d['date'], errors='coerce')
    for col in ['valence', 'arousal']:
        d[col] = pd.to_numeric(d[col], errors='coerce')
    d['macro_stance'] = group_macro_stances(d)
    bilingual_aspect = 'Bilingual Education & Immigrant Language Scaffolding'
    d['policy_aspect'] = d['policy_aspect'].replace({
        'Indigenous Cultural Preservation & Language Sovereignty': bilingual_aspect,
        'Linguistic Sovereignty in Hawaiian Immersion Schools': bilingual_aspect,
    })
    return d

df = load_data()
st.sidebar.header('Filter entries')
stakeholder_groups = sorted(df['stakeholder_group'].dropna().unique())
selected_groups = st.sidebar.multiselect(
    'Stakeholder group', stakeholder_groups, default=stakeholder_groups, help=STAKEHOLDER_DEFINITION,
)
selected_stances = st.sidebar.multiselect(
    'Macro stance', sorted(df['macro_stance'].dropna().unique()),
    help='The broad position expressed in an entry. See the stance definitions under Key terms.',
)
f = df[df['stakeholder_group'].isin(selected_groups)].copy()
if selected_stances:
    f = f[f['macro_stance'].isin(selected_stances)]

if not f.empty:
    n1, n2, n3 = st.columns(3)
    n1.metric('Matching entries', f'{len(f):,}')
    n2.metric('Mean valence', f'{f.valence.mean():.2f}', help=f'{VALENCE_DEFINITION} Mean is the average across matching entries.')
    n3.metric('Mean arousal', f'{f.arousal.mean():.2f}', help=f'{AROUSAL_DEFINITION} Mean is the average across matching entries.')

overview, findings, evidence, policy, methods = st.tabs([
    'Overview', 'Research findings', 'Explore evidence',
    'Policy design studio', 'Conclusion, Discussion and Next Steps',
])

with findings:
    show_research_findings()

with policy:
    show_policy_builder(df)

with methods:
    st.subheader('Discussion')
    st.markdown(
        'We found that the topics people discussed most often differed from the topics that drew '
        'the strongest emotional responses. Permissive integration drew the most discussion, '
        'while due process and AI-detector disputes had the highest average arousal. '
        'Districts should consider both how often an issue comes up and how strongly people respond. '
        'We also identified a risk that blanket bans and reliance on unreliable AI detectors can '
        'deepen anxiety and distrust among families.'
    )
    st.subheader('Conclusions and district recommendations')
    st.markdown(
        'We recommend setting district-wide standards for privacy and grading and designing classroom '
        'activities and assessments that build critical thinking and AI literacy.\n\n'
        '- **District.** Audit vendor contracts, prohibit vendors from using student essays to train models, '
        'provide equitable access and staff training, and require evidence beyond an AI-detector result '
        'before disciplining a student.\n'
        '- **Classroom.** Use AI for guided tutoring that prompts student reasoning and supports multilingual '
        'learners. Set expectations for citing AI use and teach students to write prompts and check for bias.\n'
        '- **Grading.** Use oral defenses, handwritten exams, and in-class essays for high-stakes assessments '
        'so students can show their reasoning.'
    )
    st.subheader('Limitations and next steps')
    st.markdown(
        'Our sources, including platforms like Reddit, may overrepresent people who choose to post publicly. '
        'K–5 educators, special education teachers, and families who speak languages other than English '
        'are underrepresented in our data. In future surveys of local students, families, and community '
        'members, we should actively seek input from these groups so their perspectives are better represented. '
        'We could then pair the discussion data with quantitative measures of how AI policies '
        'are implemented and how they relate to student learning outcomes.'
    )

if f.empty:
    st.warning('No entries match the current filters.')
    st.stop()

with overview:
    st.subheader('Entries by stakeholder group')
    entry_counts = (
        f['stakeholder_group'].value_counts()
        .reindex(selected_groups, fill_value=0)
        .rename_axis('stakeholder_group')
        .reset_index(name='entries')
        .sort_values('entries', ascending=False)
    )
    entry_chart = px.bar(
        entry_counts, x='entries', y='stakeholder_group', orientation='h',
        text='entries', height=320,
        labels={'entries': 'Matching entries', 'stakeholder_group': 'Stakeholder group'},
    )
    entry_chart.update_xaxes(rangemode='tozero', tickformat=',d')
    entry_chart.update_yaxes(title_text=None, autorange='reversed')
    show_chart(entry_chart)

    st.subheader('Macro stances by stakeholder')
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
    with st.container(key='stances-chart'):
        show_chart(fig)
    show_storytelling_charts(f, len(df))
    st.caption(
        'Percentages describe entries in the filtered corpus, not percentages of U.S. teachers, students, or parents.',
        help=(
            'If you filter to teachers and see 30% Permissive Integration, that means 30 out of every 100 '
            'matching teacher entries were classified that way. The dataset draws from sources such as Reddit, '
            'YouTube, and school board meetings, and one person may contribute multiple entries. These shares '
            'describe the collected discussions and cannot tell you how common a view is among all U.S. teachers.'
        ),
    )
    show_core_variable_mapping(f, stakeholder_groups)
    show_valence_by_policy_aspect(f)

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
