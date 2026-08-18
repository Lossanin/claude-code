import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--run-network", action="store_true", default=False,
        help="run tests that need real network access (tests/integration)",
    )


@pytest.fixture(autouse=True)
def _skip_network_tests(request):
    if "integration" in str(request.node.fspath) and not request.config.getoption("--run-network"):
        pytest.skip("requires --run-network (real TDX server connectivity)")
