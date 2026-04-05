"""APScheduler-based scheduler for monitoring jobs."""

import asyncio
import signal
import sys

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from .monitor_worker import run_monitoring_cycle, MONITORING_TARGETS


def create_scheduler() -> AsyncIOScheduler:
    """Create and configure the monitoring scheduler."""
    scheduler = AsyncIOScheduler()

    # Daily checks — state-level legislation (2 AM AEST = 16:00 UTC)
    daily_targets = [t for t in MONITORING_TARGETS if t["schedule"] == "daily"]
    scheduler.add_job(
        run_monitoring_cycle,
        "cron",
        hour=16,
        minute=0,
        args=[daily_targets],
        id="daily_monitor",
        name="Daily NSW legislation check",
    )

    # Weekly checks — Council DCPs (Sunday 3 AM AEST = 17:00 UTC)
    weekly_targets = [t for t in MONITORING_TARGETS if t["schedule"] == "weekly"]
    scheduler.add_job(
        run_monitoring_cycle,
        "cron",
        day_of_week="sun",
        hour=17,
        minute=0,
        args=[weekly_targets],
        id="weekly_monitor",
        name="Weekly Council DCP/LEP check",
    )

    return scheduler


def main():
    """Run the scheduler as a standalone process."""
    print("NSW Permit AI — Monitoring Scheduler")
    print("=" * 40)

    scheduler = create_scheduler()
    scheduler.start()

    print(f"Scheduled {len(scheduler.get_jobs())} monitoring jobs:")
    for job in scheduler.get_jobs():
        print(f"  - {job.name}: next run at {job.next_run_time}")

    # Graceful shutdown
    loop = asyncio.get_event_loop()

    def shutdown(sig, frame):
        print(f"\nReceived {sig}, shutting down gracefully...")
        scheduler.shutdown(wait=False)
        loop.stop()
        sys.exit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    try:
        loop.run_forever()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        scheduler.shutdown()


if __name__ == "__main__":
    main()
