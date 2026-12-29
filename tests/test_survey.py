from vitrine.survey import survey


def test_reads_what_is_there_and_names_gaps(project):
    (project.path / "package.json").write_text('{"name": "demo", "description": "A demo", "private": true}')
    (project.path / "README.md").write_text("# Demo\n\n## Install\n\n```sh\n# not a heading\n```\n\n[site](https://example.com)\n")
    facts = survey(project.path)
    assert facts["described_as"] == {"package.json": {"name": "demo", "description": "A demo"}}
    assert facts["readme"]["headings"] == ["Demo", "Install"]
    assert facts["readme"]["says_how_to_run"] and facts["readme"]["links"] == ["https://example.com"]
    assert facts["has"]["manifest"] and facts["repo"] is None
    assert any("licence" in g for g in facts["likely_gaps"])


def test_survives_an_empty_folder(tmp_path):
    assert "There is no README." in survey(tmp_path)["likely_gaps"]
