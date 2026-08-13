from .hr_ge import HRGeCollector
from .jobs_ge import JobsGeCollector

ENABLED_COLLECTORS = [JobsGeCollector(), HRGeCollector()]

