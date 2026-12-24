document.documentElement.classList.add("patrons-ready");

const list = document.getElementById("patronsList");

if (new URLSearchParams(window.location.search).get("refresh") === "patron") {
    setTimeout(loadPatrons, 1000);
}

async function loadPatrons() {
    if (!list) return;
    list.textContent = "Loading patrons...";
    try {
        const response = await fetch("/api/patrons", { cache: "no-store" });
        const data = await response.json();
        const patrons = data.patrons || [];
        list.innerHTML = "";
        if (!patrons.length) {
            list.textContent = "No active patrons yet.";
            return;
        }
        patrons.forEach(patron => {
            const card = document.createElement("article");
            card.className = "patron-card";
            const name = document.createElement("strong");
            name.textContent = patron.name;
            const amount = document.createElement("span");
            amount.textContent = `GBP ${(Number(patron.monthly_amount) / 100).toFixed(2)} monthly`;
            card.append(name, amount);
            list.appendChild(card);
        });
    } catch (error) {
        list.textContent = "Patrons could not be loaded.";
    }
}

loadPatrons();