"""Summarize real Project 2 k6 and HPA measurements into readable charts.

Replace scripts/summarize_results.py with this file, then run:
    python scripts/summarize_results.py

Never invents readings; 0 is displayed as zero, missing values are marked N/A.
"""
import csv
import json
import math
import statistics
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / 'evidence'
SCENARIOS = ('low', 'increasing', 'decreasing')


def metric(obj, name, key='avg'):
    try:
        raw = obj['metrics'][name]['values'][key]
        n = float(raw)
        return n if math.isfinite(n) else None
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def fmt(value, digits=2):
    return 'not measured' if value is None else f'{value:.{digits}f}'


def plot_bars(rows, filename, field, title, ylabel, suffix='', digits=2):
    fig, ax = plt.subplots(figsize=(9, 4.7))
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.set_xlabel('Load scenario')
    ax.set_ylim(bottom=0)
    if not rows:
        ax.text(.5, .5, 'No k6 summary files found\nRun the load tests first',
                ha='center', va='center', transform=ax.transAxes, fontsize=12)
        ax.set_xticks([])
    else:
        labels = [r['scenario'] for r in rows]
        values = [r[field] for r in rows]
        valid_values = [x for x in values if x is not None]
        ymax = max(valid_values) if valid_values else 0
        ax.set_ylim(0, ymax * 1.35 if ymax > 0 else 1)
        # Missing metrics are deliberately NOT converted into zero measurements.
        positions = list(range(len(labels)))
        bars = ax.bar(positions, [v if v is not None else 0 for v in values], width=.55)
        ax.set_xticks(positions, labels)
        for bar, val in zip(bars, values):
            text = 'N/A' if val is None else f'{val:.{digits}f}{suffix}'
            y = bar.get_height()
            ax.annotate(text, (bar.get_x() + bar.get_width() / 2, y),
                        xytext=(0, 7), textcoords='offset points',
                        ha='center', va='bottom', fontsize=10)
        if valid_values and all(x == 0 for x in valid_values):
            ax.text(.5, .72, 'All recorded values are 0', ha='center',
                    va='center', transform=ax.transAxes, fontsize=11)
        if not valid_values:
            ax.text(.5, .65, 'Metric not found in k6 summaries',
                    ha='center', va='center', transform=ax.transAxes, fontsize=11)
    fig.tight_layout()
    fig.savefig(E / filename, dpi=160)
    plt.close(fig)


def no_samples_plot(filename, title, message):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.set_title(title)
    ax.text(.5, .5, message, transform=ax.transAxes, ha='center', va='center', fontsize=12)
    ax.set_xticks([])
    ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(E / filename, dpi=160)
    plt.close(fig)


def load_hpa_samples():
    path = E / 'hpa-timeseries.csv'
    if not path.exists():
        print('Missing HPA telemetry:', path)
        return [], []
    samples = []
    problems = []
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        for line_num, r in enumerate(reader, start=2):
            if r.get('sampling_error'):
                problems.append((line_num, r['sampling_error']))
            current = r.get('replicas_current', '').strip()
            if not current:
                continue
            try:
                raw_cpu = r.get('hpa_cpu_util_percent', '').strip()
                raw_cpu_m = r.get('pod_cpu_total_mcores', '').strip()
                samples.append({
                    'timestamp': datetime.fromisoformat(r['timestamp_utc']),
                    'phase': r.get('phase', ''),
                    'replicas': float(current),
                    'cpu': float(raw_cpu) if raw_cpu else None,
                    'cpu_m': float(raw_cpu_m) if raw_cpu_m else None,
                })
            except (KeyError, ValueError) as exc:
                problems.append((line_num, f'Bad sample: {exc}'))
    return samples, problems


def plot_hpa(samples):
    if not samples:
        no_samples_plot('hpa-replicas.png', 'Observed Auth replicas',
                        'No HPA replica samples were recorded\nCheck evidence/hpa-timeseries.csv')
        no_samples_plot('hpa-cpu.png', 'Observed HPA CPU utilization',
                        'No HPA CPU samples were recorded\nCheck evidence/hpa-timeseries.csv')
        return
    fig, ax = plt.subplots(figsize=(10, 4.5))
    x = [r['timestamp'] for r in samples]
    y = [r['replicas'] for r in samples]
    ax.step(x, y, where='post')
    ax.set_ylabel('Auth replicas')
    ax.set_xlabel('UTC time')
    ax.set_title('Observed Auth replica count through load phases')
    ax.set_ylim(0, max(2, max(y) + 1))
    ax.tick_params(axis='x', rotation=25)
    ax.text(.02, .95, f'Observed: {min(y):.0f} to {max(y):.0f} replicas',
            va='top', transform=ax.transAxes)
    if max(y) <= 1:
        ax.text(.5, .67, 'No scale-out observed in the recorded samples',
                ha='center', transform=ax.transAxes)
    fig.tight_layout()
    fig.savefig(E / 'hpa-replicas.png', dpi=160)
    plt.close(fig)

    cpus = [r for r in samples if r['cpu'] is not None]
    if not cpus:
        no_samples_plot('hpa-cpu.png', 'Observed HPA CPU utilization',
                        'Replica samples exist, but HPA CPU utilization is missing\nCheck HPA status and Metrics Server')
    else:
        fig, ax = plt.subplots(figsize=(10, 4.5))
        ax.plot([r['timestamp'] for r in cpus], [r['cpu'] for r in cpus], marker='.', markersize=3)
        ax.axhline(60, linestyle='--', label='HPA CPU target: 60%')
        ax.legend()
        ax.set_ylabel('Average Auth CPU / requested CPU (%)')
        ax.set_xlabel('UTC time')
        ax.set_ylim(0, max(70, max(r['cpu'] for r in cpus) * 1.2))
        ax.set_title('Observed CPU utilization used by HPA')
        ax.tick_params(axis='x', rotation=25)
        fig.tight_layout()
        fig.savefig(E / 'hpa-cpu.png', dpi=160)
        plt.close(fig)


def main():
    E.mkdir(exist_ok=True)
    rows = []
    for phase in SCENARIOS:
        p = E / f'{phase}-summary.json'
        if not p.exists():
            print(f'Missing {p}; that scenario will not be plotted.')
            continue
        try:
            obj = json.loads(p.read_text(encoding='utf-8-sig'))
        except (OSError, json.JSONDecodeError) as exc:
            print(f'Cannot read {p}: {exc}')
            continue
        failure = metric(obj, 'http_req_failed', 'rate')
        transaction_failure = metric(obj, 'transaction_failure_rate', 'rate')
        row = {
            'scenario': phase,
            'requests_per_second': metric(obj, 'http_reqs', 'rate'),
            'response_time_avg_ms': metric(obj, 'http_req_duration', 'avg'),
            'response_time_p95_ms': metric(obj, 'http_req_duration', 'p(95)'),
            'http_error_percent': failure * 100 if failure is not None else None,
            'transaction_error_percent': transaction_failure * 100 if transaction_failure is not None else None,
            'transactions_per_second': metric(obj, 'iterations', 'rate'),
        }
        rows.append(row)
        print(f'{phase}: transactions/sec={fmt(row["transactions_per_second"])}, '
              f'p95 latency ms={fmt(row["response_time_p95_ms"])}, '
              f'transaction errors %={fmt(row["transaction_error_percent"])}')

    out = E / 'performance-summary.csv'
    headers = ['scenario', 'requests_per_second', 'response_time_avg_ms',
               'response_time_p95_ms', 'http_error_percent',
               'transaction_error_percent', 'transactions_per_second']
    with out.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)

    plot_bars(rows, 'throughput.png', 'transactions_per_second',
              'Completed transactions per second', 'Transactions per second')
    plot_bars(rows, 'response-time.png', 'response_time_p95_ms',
              'HTTP p95 response time', 'p95 latency (ms)')
    plot_bars(rows, 'errors.png', 'transaction_error_percent',
              'Transaction failure rate', 'Failed transactions (%)', suffix='%')
    samples, problems = load_hpa_samples()
    plot_hpa(samples)
    if problems:
        print(f'Warning: {len(problems)} Kubernetes sample errors. First few:')
        for line_num, message in problems[:5]:
            print(f'  CSV line {line_num}: {message}')

    lines = [
        '# Measured results (generated from actual evidence)',
        '',
        'Generated only from on-disk k6 summaries and Kubernetes telemetry. No values are simulated.',
        '',
        '| Scenario | Transaction rate/s | HTTP request rate/s | HTTP avg latency ms | HTTP p95 latency ms | Transaction failures % |',
        '|---|---:|---:|---:|---:|---:|',
    ]
    for r in rows:
        lines.append('| ' + r['scenario'] + ' | ' + ' | '.join(fmt(r[k]) for k in
            ('transactions_per_second', 'requests_per_second', 'response_time_avg_ms',
             'response_time_p95_ms', 'transaction_error_percent')) + ' |')
    lines.extend(['', '## HPA observations', ''])
    for phase in SCENARIOS:
        points = [r for r in samples if r['phase'] == phase]
        if not points:
            lines.append(f'- {phase}: No Kubernetes samples found.')
        else:
            rep = [r['replicas'] for r in points]
            cpu = [r['cpu'] for r in points if r['cpu'] is not None]
            lines.append(f'- {phase}: replicas min={min(rep):.0f}, max={max(rep):.0f}, final={rep[-1]:.0f}; '
                + ('HPA CPU utilization mean=' + fmt(statistics.mean(cpu)) + '%.' if cpu else 'HPA CPU utilization unavailable.'))
    if samples:
        all_rep = [r['replicas'] for r in samples]
        lines.extend(['', f'Observed replica range: {min(all_rep):.0f} to {max(all_rep):.0f}.',
                      'Actual scaling must be checked against the time series and test logs.'])
    else:
        lines.extend(['', 'No HPA samples recorded; do not claim automatic scaling occurred.'])
    if problems:
        lines.extend(['', f'## Data collection warnings ({len(problems)})',
                      '', 'Inspect evidence/hpa-timeseries.csv sampling_error values.'])
    lines.extend(['', '## Evidence files', '',
                  '- hpa-timeseries.csv: actual Kubernetes HPA samples.',
                  '- *-summary.json: raw k6 summaries.',
                  '- *-k6-console.log: k6 test logs.',
                  '- hpa-replicas.png, hpa-cpu.png, throughput.png, response-time.png, errors.png: plots of measured values or explicit missing-data notices.',
                  '', '## Discussion checklist', '',
                  '1. Did Auth scale above one replica under increasing traffic, then scale down? Cite timestamps.',
                  '2. Compare observed throughput, p95 latency, failures and CPU across the three scenarios.',
                  '3. Discuss bottlenecks only when supported by observations.',
                  '4. HTTP request rate and end-to-end transaction rate measure different things.'])
    (E / 'measured-results.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('Wrote:', out)
    print('Wrote:', E / 'measured-results.md')
    print('Regenerated five charts in:', E)


if __name__ == '__main__':
    main()
