import json
from audiencegraph.demo import snapshot
from audiencegraph.models import Query
from audiencegraph.workflow import run
if __name__=='__main__':
    print(json.dumps(run(snapshot(),Query(question='What products are associated with loyal customers?',audience='loyal',compare_to='intent',as_of='2026-01-01T00:00:00Z')),indent=2))
