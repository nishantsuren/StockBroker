import sys
import os
import time
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from scipy import stats as scipy_stats

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.sentiment import load_latest_index, load_index_history, load_recent_article_scores
from backtest.correlation import run_backtest, MIN_TRADING_DAYS

_REFRESH_SECONDS = 60

_LABEL_COLOURS = {
    'BULLISH':  '#28a745',
    'BEARISH':  '#dc3545',
    'NEUTRAL':  '#6c757d',
    'positive': '#28a745',
    'negative': '#dc3545',
    'neutral':  '#6c757d',
}

st.set_page_config(page_title='StockBroker — MSI Dashboard', layout='wide')
st.title('Market Sentiment Index')

tab_live, tab_backtest = st.tabs(['Live', 'Backtest'])

# ── Tab 1: Live Dashboard ─────────────────────────────────────────────────────
with tab_live:
    latest = load_latest_index()

    if latest is None:
        st.warning('No sentiment index data yet. Run main.py to start computing the MSI.')
    else:
        score   = latest['score']
        label   = latest['label']
        comp_at = latest['computed_at']

        colour = _LABEL_COLOURS.get(label, '#6c757d')

        col_score, col_label, col_meta = st.columns([1, 1, 2])

        with col_score:
            st.metric('MSI Score', f'{score:.3f}')

        with col_label:
            st.markdown(
                f"<h2 style='color:{colour}; margin-top:8px'>{label}</h2>",
                unsafe_allow_html=True,
            )

        with col_meta:
            st.caption(f"Last computed: {comp_at.strftime('%Y-%m-%d %H:%M UTC')}")
            st.caption(
                f"Window: {latest['window_hours']}h  |  "
                f"Half-life: {latest['half_life_hours']}h  |  "
                f"Articles: {latest['article_count']}"
            )

    st.divider()

    st.subheader('MSI — Last 24 Hours')

    history = load_index_history(hours=24)

    if not history:
        st.info('No trend data yet.')
    else:
        df_hist = pd.DataFrame(history)

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=df_hist['computed_at'],
            y=df_hist['score'],
            mode='lines+markers',
            name='MSI',
            line=dict(color='#4c9be8', width=2),
            marker=dict(size=4),
        ))
        fig.add_hline(
            y=0.15, line_dash='dot', line_color=_LABEL_COLOURS['BULLISH'],
            annotation_text='BULLISH threshold', annotation_position='bottom right',
        )
        fig.add_hline(
            y=-0.15, line_dash='dot', line_color=_LABEL_COLOURS['BEARISH'],
            annotation_text='BEARISH threshold', annotation_position='top right',
        )
        fig.add_hline(y=0, line_dash='dash', line_color='#aaaaaa', line_width=1)
        fig.update_layout(
            yaxis=dict(range=[-1.0, 1.0], title='Score'),
            xaxis=dict(title='Time (UTC)'),
            margin=dict(l=40, r=40, t=20, b=40),
            height=320,
            showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    st.subheader('Recent Article Scores (last 50)')

    articles = load_recent_article_scores(limit=50)

    if not articles:
        st.info('No article sentiment scores yet.')
    else:
        df_art = pd.DataFrame(articles)

        if 'published_at' in df_art.columns:
            df_art['published_at'] = pd.to_datetime(df_art['published_at'], utc=True) \
                                       .dt.strftime('%Y-%m-%d %H:%M')
        for col in ('raw_score', 'confidence', 'weighted_score'):
            df_art[col] = df_art[col].round(4)

        def _colour_label(val: str) -> str:
            bg = {'positive': '#d4edda', 'negative': '#f8d7da', 'neutral': '#e2e3e5'}
            return f"background-color: {bg.get(str(val).lower(), '')}"

        styled = df_art.style.applymap(_colour_label, subset=['sentiment_label'])
        st.dataframe(styled, use_container_width=True, hide_index=True)

# ── Tab 2: Backtest ───────────────────────────────────────────────────────────
with tab_backtest:
    st.subheader('MSI vs Nifty 50 — Historical Backtest')
    st.caption(
        'For each trading day, the last MSI score before market open (09:00 IST) '
        'is compared to the next-day return to measure predictive value.'
    )

    col_from, col_to, col_btn = st.columns([1, 1, 1])
    with col_from:
        bt_start = st.date_input('From', value=date.today() - timedelta(days=90), key='bt_start')
    with col_to:
        bt_end = st.date_input('To', value=date.today(), key='bt_end')
    with col_btn:
        st.write('')  # vertical alignment spacer
        run_clicked = st.button('Run Backtest', use_container_width=True)

    if run_clicked:
        if bt_start >= bt_end:
            st.error('"From" must be earlier than "To".')
        else:
            with st.spinner('Fetching Nifty data and computing correlations…'):
                st.session_state['bt_result'] = run_backtest(bt_start, bt_end)
                st.session_state['bt_range'] = (bt_start, bt_end)

    result = st.session_state.get('bt_result')

    if result is None and 'bt_range' in st.session_state:
        st.warning(
            f'Not enough aligned trading days (minimum {MIN_TRADING_DAYS} required). '
            'The MSI history may be too short — run main.py longer to accumulate data.'
        )
    elif result is not None:
        st.divider()

        # ── Summary metrics ──────────────────────────────────────────────────
        m1, m2, m3, m4 = st.columns(4)
        m1.metric('Trading Days', result.trading_days)
        m2.metric('Pearson r', f'{result.pearson_r:.3f}')
        m3.metric('p-value', f'{result.pearson_p:.3f}')
        m4.metric('Directional Accuracy', f'{result.directional_accuracy * 100:.1f}%')

        st.divider()

        col_scatter, col_bar = st.columns(2)

        # ── Scatter plot: MSI score vs next-day return ────────────────────────
        with col_scatter:
            st.subheader('MSI Score vs Next-Day Return')
            df = result.aligned_df
            signal_colour = df['signal'].map({
                'BULLISH': _LABEL_COLOURS['BULLISH'],
                'NEUTRAL': _LABEL_COLOURS['NEUTRAL'],
                'BEARISH': _LABEL_COLOURS['BEARISH'],
            })

            fig_scatter = go.Figure()
            for sig, colour in [
                ('BULLISH', _LABEL_COLOURS['BULLISH']),
                ('NEUTRAL', _LABEL_COLOURS['NEUTRAL']),
                ('BEARISH', _LABEL_COLOURS['BEARISH']),
            ]:
                mask = df['signal'] == sig
                fig_scatter.add_trace(go.Scatter(
                    x=df.loc[mask, 'msi_score'],
                    y=df.loc[mask, 'next_day_return'],
                    mode='markers',
                    name=sig,
                    marker=dict(color=colour, size=6, opacity=0.7),
                ))

            # Trend line via linear regression
            slope, intercept, *_ = scipy_stats.linregress(
                df['msi_score'].values, df['next_day_return'].values
            )
            x_range = [float(df['msi_score'].min()), float(df['msi_score'].max())]
            y_trend = [slope * x + intercept for x in x_range]
            fig_scatter.add_trace(go.Scatter(
                x=x_range, y=y_trend,
                mode='lines',
                name='Trend',
                line=dict(color='#ffffff', width=1, dash='dash'),
                showlegend=True,
            ))

            fig_scatter.add_hline(y=0, line_dash='dot', line_color='#555555', line_width=1)
            fig_scatter.add_vline(x=0, line_dash='dot', line_color='#555555', line_width=1)
            fig_scatter.update_layout(
                xaxis=dict(title='MSI Score'),
                yaxis=dict(title='Next-Day Return', tickformat='.1%'),
                margin=dict(l=40, r=20, t=20, b=40),
                height=360,
                legend=dict(orientation='h', yanchor='bottom', y=1.02),
            )
            st.plotly_chart(fig_scatter, use_container_width=True)

        # ── Bar chart: average return per signal ──────────────────────────────
        with col_bar:
            st.subheader('Average Return by Signal')
            signals = ['BULLISH', 'NEUTRAL', 'BEARISH']
            avg_returns = [
                result.avg_return_bullish,
                result.avg_return_neutral,
                result.avg_return_bearish,
            ]
            counts = [result.n_bullish, result.n_neutral, result.n_bearish]
            bar_colours = [
                _LABEL_COLOURS['BULLISH'],
                _LABEL_COLOURS['NEUTRAL'],
                _LABEL_COLOURS['BEARISH'],
            ]

            fig_bar = go.Figure(go.Bar(
                x=signals,
                y=avg_returns,
                marker_color=bar_colours,
                text=[f'{r:+.2%}<br>({n} days)' for r, n in zip(avg_returns, counts)],
                textposition='outside',
            ))
            fig_bar.add_hline(y=0, line_color='#aaaaaa', line_width=1)
            fig_bar.update_layout(
                yaxis=dict(title='Avg Next-Day Return', tickformat='.1%'),
                margin=dict(l=40, r=20, t=20, b=40),
                height=360,
                showlegend=False,
            )
            st.plotly_chart(fig_bar, use_container_width=True)

        # ── Detail table ──────────────────────────────────────────────────────
        with st.expander('Per-day data'):
            df_display = result.aligned_df.copy()
            df_display['next_day_return'] = df_display['next_day_return'].map('{:+.2%}'.format)
            df_display['msi_score'] = df_display['msi_score'].round(4)
            st.dataframe(df_display, use_container_width=True, hide_index=True)

# ── Auto-refresh (applies to both tabs) ──────────────────────────────────────
st.caption(f'Auto-refreshes every {_REFRESH_SECONDS} seconds.')
time.sleep(_REFRESH_SECONDS)
st.rerun()
