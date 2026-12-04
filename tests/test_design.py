def test_blog_design_defaults_to_base_and_can_change(client):
    blog = client.post("/api/blogs", json={"name": "Diary", "slug": "diary"}).json()
    assert blog["design"] == "base"
    updated = client.put(f"/api/blogs/{blog['id']}", json={"design": "journal"})
    assert updated.status_code == 200 and updated.json()["design"] == "journal"
    assert client.put(f"/api/blogs/{blog['id']}", json={"design": "otro"}).status_code == 422