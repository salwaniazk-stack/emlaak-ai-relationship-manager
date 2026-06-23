def test_twilio_voice_webhook_placeholder(client):
    response = client.post("/twilio/voice", data={"CallSid": "CA123"})

    assert response.status_code == 200
    assert response.json()["status"] == "received"
