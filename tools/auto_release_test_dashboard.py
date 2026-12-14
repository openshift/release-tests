import json
import logging
import os

import pandas as pd
import streamlit as st

from oar.core.const import ENV_VAR_GITHUB_APP_READER_ID, ENV_VAR_GITHUB_APP_READER_PRIVATE_KEY
from oar.core.github_app import GitHubApp

logger = logging.getLogger(__name__)

# Define the github access variables
repository_owner = 'openshift'
repository_name = 'release-tests'
directory_path = '_releases'
branch_name = 'record'

# Read the GitHub App credentials from environment variables
github_app_id = os.environ.get(ENV_VAR_GITHUB_APP_READER_ID)
github_app_private_key = os.environ.get(ENV_VAR_GITHUB_APP_READER_PRIVATE_KEY)
if not github_app_id or not github_app_private_key:
    st.warning(
        f"Oops, ENV VAR {ENV_VAR_GITHUB_APP_READER_ID} or "
        f"{ENV_VAR_GITHUB_APP_READER_PRIVATE_KEY} NOT FOUND"
    )
    st.stop()

# Create a GitHub instance with the App installation token
try:
    gh = GitHubApp(github_app_id, github_app_private_key).client_for_repo(
        repository_owner, repository_name)
except Exception:
    logger.exception("Failed to initialize GitHub App client")
    st.error(
        "Failed to initialize GitHub App client. "
        f"Please check `{ENV_VAR_GITHUB_APP_READER_ID}` and "
        f"`{ENV_VAR_GITHUB_APP_READER_PRIVATE_KEY}` "
        "and verify the app is installed on `openshift/release-tests`."
    )
    st.stop()

# Get the repository object
repo = gh.get_repo(f'{repository_owner}/{repository_name}')


def get_col_state(file_content):
    """
    Get job state: Accepted, Rejected, Pending
    """
    if 'accepted' in file_content:
        if file_content['accepted']:
            accepted = 'Accepted'
        elif 'manual_promotion' in file_content:
            accepted = 'Accepted (Manually Promoted)'
        else:
            accepted = 'Rejected'
    else:
        accepted = 'Pending'

    return accepted


def get_col_test_summary(file_content):
    """
    Get test summary for single job
    S: success, 1 or 2 successful jobs (including 2 retried jobs)
    F: failure
    WIP: pending
    """
    job_summaries = []
    job_links = []
    job_result = file_content['result']
    for job in job_result:
        results = []
        first_job = job['firstJob']
        if 'jobURL' not in first_job:
            # it means the job is just triggered, skip this file
            continue
        results.append(first_job['jobState'])
        job_links.append(first_job['jobURL'])
        if 'retriedJobs' in job:
            for retried_job in job['retriedJobs']:
                if 'jobURL' not in retried_job:
                    continue
                results.append(retried_job['jobState'])
                job_links.append(retried_job['jobURL'])

        if 'pending' in results:
            job_summaries.append('P')
        else:
            if len(results) == 1 and results.count('success') == 1:
                job_summaries.append('S')
            elif len(results) == 3 and results.count('success') == 2:
                job_summaries.append('S')
            else:
                job_summaries.append('F')

    return job_summaries, job_links


@st.dialog("Prow Job Links")
def dialog_with_links(links: list[str]):
    legacy_deck = "https://qe-private-deck-ci.apps.ci.l2s4.p1.openshiftapps.com/"
    core_deck = "https://qe-private-deck-ci.apps.master.ci.devcluster.openshift.com/"
    logs_prefix = f"{core_deck}view/gs/qe-private-deck/logs/"
    for link in links:
        if link.startswith(legacy_deck):
            link = core_deck + link.removeprefix(legacy_deck)
        st.link_button(link.removeprefix(logs_prefix), url=link)


@st.cache_data(ttl='3h')
def load_test_results(release='4.12'):
    # Get the contents of the specified directory
    directory_contents = repo.get_contents(
        path=directory_path, ref=branch_name)
    table_data = []
    for file in directory_contents:
        if file.name.startswith('ocp-test-result') and f'-{release}.' in file.name:
            try:
                file_content = json.loads(file.decoded_content.decode('utf-8'))
                job_summary, job_links = get_col_test_summary(file_content)
                table_data.append(
                    {'Build': file.html_url,
                     'State': get_col_state(file_content),
                     'Test Result Summary': job_summary,
                     "Prow Jobs": job_links
                     })
            except json.JSONDecodeError:
                # don't need to handle the parsing error
                pass

    return pd.DataFrame(table_data)


# start to write page elements
st.set_page_config(layout='wide')
st.markdown("<h2 style='text-align: center'>Auto Release Test Results</h2>",
            unsafe_allow_html=True)
cola, colb = st.columns(2, vertical_alignment='bottom')
# define a select box to choose minor release, don't load all the test results together
with cola:
    release = st.selectbox(
        'Choose minor release',
        ("4.12", "4.13", "4.14", "4.15", "4.16", "4.17", "4.18", "4.19", "4.20", "4.21", "4.22", "4.23", "5.0", "5.1")
    )
# clear cache manually if you want to get latest results
with colb:
    if st.button("Refresh"):
        st.cache_data.clear()
# load test results and create dataframe
df = load_test_results(release)
event = st.dataframe(
    df,
    column_config={
        "Build": st.column_config.LinkColumn(
            display_text=r"https://github\.com/openshift/release-tests/blob/record/_releases/ocp-test-result-(\d.*\d+)-",
        ),
        "Prow Jobs": None
    },
    hide_index=True,
    height=1000,
    use_container_width=True,
    selection_mode='single-row',
    on_select='rerun'
)

# select event handler
if row := event['selection']['rows']:
    links = df.iloc[row]['Prow Jobs'].values[0]
    dialog_with_links(links)
