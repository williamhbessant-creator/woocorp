const form = document.getElementById("patronForm");
const status = document.getElementById("patronStatus");
const submit = document.getElementById("patronSubmit");

const params = new URLSearchParams(window.location.search);
if (params.get("donation") === "success") {
    status.textContent = "Thank you. Your subscription is being confirmed.";
} else if (params.get("donation") === "cancelled") {
    status.textContent = "Checkout cancelled. You have not been charged.";
}

form?.addEventListener("submit", async event => {
    event.preventDefault();
    const name = document.getElementById("patronName").value.trim();
    const pounds = Number(document.getElementById("patronAmount").value);
    if (!name || !Number.isFinite(pounds) || pounds < 1 || pounds > 100) {
        status.textContent = "Enter a name and an amount between GBP 1 and GBP 100.";
        return;
    }

    submit.disabled = true;
    submit.textContent = "Opening secure checkout...";
    status.textContent = "";
    try {
        const response = await fetch("/api/donations/checkout", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                name,
                amount_pence: Math.round(pounds * 100),
            }),
        });
        const data = await response.json();
        if (!response.ok || !data.url) throw new Error(data.error || "Could not start checkout.");
        window.location.href = data.url;
    } catch (error) {
        status.textContent = error.message || "Could not start checkout.";
        submit.disabled = false;
        submit.textContent = "Continue to secure checkout";
    }
});