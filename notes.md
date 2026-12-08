Counter vs histogram: A counter only goes up and counts events, such as requests served. A histogram sorts each duration into buckets (under 0.05s, under 0.1s, and so on), so Prometheus can work out percentiles like p95. An average hides slow requests: 99 requests at 0.05s and one at 5s average about 0.1s, which looks fine while one user waited 5 seconds.

The other label: Every distinct label value creates a new set of stored metrics. If each random URL got its own label, a bot scanning the site could create thousands of series and overload the monitoring system. This is the cardinality problem, so labels stay a small, known set.

Threads: Prometheus fetches /metrics on a timer. A single-threaded server would make that fetch wait behind a slow request, leaving gaps in the graphs exactly when something is wrong.
