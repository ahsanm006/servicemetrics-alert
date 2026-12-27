# Service Metrics & Alerting
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A local monitoring lab for a small Python HTTP service using Prometheus, Grafana and Alertmanager. The idea was to understand what happens between an application exposing metrics and an alert actually reaching Alertmanager when the service starts failing.

I worked on this project as part of my DevOps learning roadmap, using Claude Code to assist with implementation. I ran the stack locally, generated traffic, checked the metrics and troubleshot the alerting flow.

## Stack

| Tool | Purpose |
| --- | --- |
| Python 3.12 | Demo HTTP service |
| prometheus-client 0.21.1 | Application instrumentation |
| Prometheus 2.55.1 | Metrics collection and alert evaluation |
| Grafana 11.3.0 | Metrics visualization |
| Alertmanager 0.27.0 | Alert reception and grouping |
| Docker Compose | Running the services together |
| Bash, curl and Python 3 | Traffic generation and alert state monitoring |

## How it works

```mermaid
flowchart LR
    T[Traffic script / curl] --> A[Python HTTP service]
    P[Prometheus] -->|Scrapes /metrics| A
    G[Grafana] -->|Queries metrics| P
    P -->|Firing alerts| M[Alertmanager]
    W[Alert watcher] -->|Queries rule state| P
```

The application exposes a counter for HTTP requests and a histogram for request duration. Prometheus scrapes the application every 5 seconds and evaluates the alert rule at the same interval. Grafana reads the collected metrics from Prometheus, while Alertmanager receives alerts when the configured condition is met.

All published ports are bound to localhost. The containers communicate using their Docker Compose service names.

## Repository structure

```text
servicemetrics-alert/
├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── server.py
├── alertmanager/
│   └── alertmanager.yml
├── prometheus/
│   ├── prometheus.yml
│   └── alerts.yml
├── grafana/
│   ├── dashboards/
│   │   └── service-metrics.json
│   └── provisioning/
│       ├── dashboards/
│       │   └── dashboards.yml
│       └── datasources/
│           └── prometheus.yml
├── scripts/
│   ├── traffic.sh
│   └── watch-alert.sh
├── docs/
│   └── alert-transitions.txt
├── compose.yaml
├── notes.md
├── .gitignore
└── README.md
```

## Running locally

Requirements: Docker with the Compose plugin, Bash, curl and Python 3 on the host (for the alert watcher).

```bash
git clone https://github.com/ahsanm006/servicemetrics-alert.git
cd servicemetrics-alert
sudo docker compose up -d --build
sudo docker compose ps
```

The `sudo` prefix can be omitted if your Docker setup does not require it.

| Service | Local URL |
| --- | --- |
| Demo service | http://127.0.0.1:8088/ok |
| Raw metrics | http://127.0.0.1:8088/metrics |
| Prometheus | http://127.0.0.1:9090 |
| Prometheus targets | http://127.0.0.1:9090/targets |
| Prometheus alerts | http://127.0.0.1:9090/alerts |
| Alertmanager | http://127.0.0.1:9093 |
| Grafana | http://127.0.0.1:3000 |

Grafana uses `admin` as the username and, by default, the password. To override the password, create a local `.env` file before starting the stack and set `GRAFANA_ADMIN_PASSWORD` to a password of your choice. Do not commit that file; make sure `.env` is ignored by Git.

## Demo application

| Endpoint | Response | Purpose |
| --- | --- | --- |
| `/ok` | HTTP 200 | Normal traffic, with a simulated delay of 10–100 ms |
| `/slow` | HTTP 200 | Slow traffic, with a simulated delay of 0.5–1.5 seconds |
| `/fail` | HTTP 500 | Simulated application failure |
| `/metrics` | Prometheus metrics | Scrape endpoint |
| Other paths | HTTP 404 | Unknown routes |

The application uses Python's threaded HTTP server so that a slow request does not block other requests or the metrics endpoint. The application must listen on `0.0.0.0` inside the container for the other Compose services to reach it; the host port remains bound to localhost. The standalone Python server defaults to `127.0.0.1`.

## Metrics and PromQL

The two main application metrics are:

- `http_requests_total`: counter with `path` and `status` labels. Used to calculate request rate and error rate.
- `http_request_duration_seconds`: histogram with a `path` label. Used to examine latency distributions and estimate percentiles.

Unknown paths are grouped under the `other` label instead of creating a separate time series for every URL. Requests to `/metrics` are excluded from these application request metrics.

Some queries to try in Prometheus:

**Requests per second**

```promql
sum(rate(http_requests_total[1m]))
```

**HTTP 5xx requests per second**

```promql
sum(rate(http_requests_total{status=~"5.."}[1m]))
```

**HTTP 5xx error percentage**

```promql
100 * sum(rate(http_requests_total{status=~"5.."}[1m]))
/ sum(rate(http_requests_total[1m]))
```

**Estimated p95 request duration in seconds**

```promql
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))
```

Rate and latency queries need traffic and enough collected samples to return useful values. The error percentage is undefined when the total request rate is zero; an error series may also be absent before any failures have occurred.

## Grafana dashboard

The Prometheus datasource and dashboard are provisioned automatically when Grafana starts. There is no need to import a dashboard manually.

Open Grafana and navigate to the **Service metrics** folder, or open [Demo service: rate, errors, latency](http://127.0.0.1:3000/d/service-metrics). The dashboard refreshes every 5 seconds and initially displays the last 15 minutes.

| Panel | What it shows |
| --- | --- |
| Request rate by status | Requests per second grouped by HTTP status code |
| Error rate | Percentage of requests returning HTTP 5xx |
| p95 latency | Estimated 95th percentile request duration in seconds |

Healthy traffic should show HTTP 200 responses, failing traffic should increase the HTTP 500 series, and slow traffic should increase p95 latency. With no traffic, some panels may show no data rather than zero.

The dashboard definition is stored in [`grafana/dashboards/service-metrics.json`](grafana/dashboards/service-metrics.json). Changes are managed through the repository rather than the Grafana UI.

## Alert rule

`HighErrorRate` is defined in `prometheus/alerts.yml`. The rule fires when both of the following remain true for 2 minutes:

- More than 50% of requests return a 5xx status.
- The total request rate exceeds 1 request per second.

Both calculations use a one-minute window. The minimum request rate prevents very low-volume traffic from triggering the alert. The `for` duration avoids firing immediately on a short spike.

The alert has a `warning` severity label. Its summary should describe the 50% threshold, not 5%. Alertmanager groups alerts by alert name and uses a local receiver. No external email, Slack or webhook destination is configured.

## Simulating traffic

The traffic script supports three modes:

```bash
scripts/traffic.sh healthy 60
scripts/traffic.sh slow 60
scripts/traffic.sh failing 240
```

The second argument is the duration in seconds. The script normally runs quietly. Its target can be overridden with `BASE_URL`.

The original failing mode alternated successful and failed requests, which produces roughly 50% errors and is not a reliable way to trigger a rule requiring strictly more than 50%. For a repeatable scripted drill, the failing branch should send only `/fail` requests:

```bash
failing) curl -s -o /dev/null "$BASE/fail" ;;
```

With that adjustment, run the watcher in one terminal and the following commands in another:

```bash
scripts/traffic.sh healthy 60
scripts/traffic.sh failing 240
scripts/traffic.sh healthy 120
```

Check the alert in Prometheus and Alertmanager during the failing phase. The manual curl drill below is the method I used to verify the full lifecycle.

To reproduce the alert lifecycle directly using curl, start the watcher in one terminal:

```bash
scripts/watch-alert.sh
```

In a second terminal, generate continuous failures:

```bash
while true; do
    curl -sS -o /dev/null http://127.0.0.1:8088/fail
    sleep 0.2
done
```

Open the Prometheus alerts page and observe the rule move from inactive to pending and then firing. Allow the full two-minute pending duration after the threshold is met. Check Alertmanager while the alert is still firing.

Stop the traffic with `Ctrl+C`, then generate healthy traffic to observe recovery:

```bash
scripts/traffic.sh healthy 120
```

The rule returns to inactive when the condition is no longer met. The exact timing depends on the query window and evaluation interval.

The watcher polls the Prometheus rules API every 5 seconds and prints a timestamp only when the alert state changes. Its target can be overridden with `PROM_URL`.

## Test results

During local testing, I confirmed that failed requests incremented the HTTP 500 counter and that Prometheus evaluated the alert through its full lifecycle.

The following transitions were observed during a manual traffic test:

```text
20:25:28 inactive
20:25:48 pending
20:27:49 firing
20:32:56 inactive
```

The pending-to-firing transition took 2 minutes and 1 second, which is consistent with the configured two-minute duration. Alertmanager reception was verified in a later run after correcting its hostname in the Prometheus configuration.

- [Recorded alert transitions](docs/alert-transitions.txt)
- [Learning notes](notes.md)

## Troubleshooting

One issue I ran into was that Prometheus showed the alert as firing but Alertmanager remained empty. I checked the Alertmanager discovery API:

```bash
curl -s http://127.0.0.1:9090/api/v1/alertmanagers | python3 -m json.tool
```

The configured hostname was `alertmanger` instead of `alertmanager`. This meant that Prometheus could evaluate the alert normally but could not deliver it to the correct Compose service. After fixing the hostname and restarting Prometheus, I confirmed that the alert appeared in Alertmanager.

Another issue was the original traffic simulation not sustaining the alert condition. I bypassed the script with a continuous curl loop and checked the raw request counters and PromQL results while traffic was running. This helped separate problems in traffic generation from problems in the monitoring configuration.

Useful commands when debugging the stack:

```bash
sudo docker compose logs --tail=50 prometheus
sudo docker compose logs --tail=50 alertmanager
curl -s http://127.0.0.1:8088/metrics | grep http_requests_total
curl -s http://127.0.0.1:9093/api/v2/alerts | python3 -m json.tool
```

## Configuration checks

```bash
sudo docker compose config --quiet
sudo docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml
sudo docker compose exec prometheus promtool check rules /etc/prometheus/alerts.yml
bash -n scripts/traffic.sh
bash -n scripts/watch-alert.sh
```

These checks validate configuration and shell syntax; the traffic drill is still needed to test actual behaviour.

## What I learned

This project helped me understand the difference between collecting metrics, evaluating alerts and delivering them. A firing alert in Prometheus does not necessarily mean it has reached Alertmanager.

I also learned why counters are useful for calculating request rates, why histograms are useful for latency percentiles, and why keeping metric labels limited matters. Running healthy and failing traffic made it easier to understand how the evaluation window and pending duration affect an alert.

## Limitations

- The receiver is local to Alertmanager; external notification delivery is not configured.
- The lab does not provision explicit persistent named volumes or production authentication.
- The alert monitors sustained HTTP errors, not every possible service failure (for example, an unreachable scrape target would need a separate alert).
- The dashboard is intended for a single demo service, rather than a distributed production environment.

## Stopping the lab

```bash
sudo docker compose down
```

This is a local learning environment, not a production monitoring deployment.
