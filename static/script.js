const body = document.body;
const navbar = document.querySelector(".navbar");
const menuToggle = document.querySelector(".menu-toggle");
const navLinksContainer = document.querySelector(".nav-links");
const themeToggle = document.getElementById("theme-toggle");

const savedTheme = localStorage.getItem("theme") || "dark";
if (savedTheme === "light") {
    body.setAttribute("data-theme", "light");
}
if (themeToggle) {
    themeToggle.textContent = body.getAttribute("data-theme") === "light" ? "🌙" : "☀️";
    themeToggle.addEventListener("click", () => {
        const isLight = body.getAttribute("data-theme") === "light";
        if (isLight) {
            body.removeAttribute("data-theme");
            localStorage.setItem("theme", "dark");
            themeToggle.textContent = "☀️";
        } else {
            body.setAttribute("data-theme", "light");
            localStorage.setItem("theme", "light");
            themeToggle.textContent = "🌙";
        }
    });
}

if (navbar) {
    window.addEventListener("scroll", () => {
        navbar.classList.toggle("scrolled", window.scrollY > 50);
    });
}

if (navbar && menuToggle && navLinksContainer) {
    const closeMenu = () => {
        navbar.classList.remove("nav-open");
        menuToggle.setAttribute("aria-expanded", "false");
    };

    menuToggle.addEventListener("click", () => {
        const open = !navbar.classList.contains("nav-open");
        navbar.classList.toggle("nav-open", open);
        menuToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });

    document.addEventListener("click", (event) => {
        if (!navbar.contains(event.target)) {
            closeMenu();
        }
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            closeMenu();
        }
    });

    navLinksContainer.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", closeMenu);
    });
}

const revealItems = document.querySelectorAll(".reveal");
if (revealItems.length) {
    const revealObserver = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add("in-view");
                revealObserver.unobserve(entry.target);
            }
        });
    }, { threshold: 0.16 });

    revealItems.forEach((item) => revealObserver.observe(item));
}

const chatStream = document.getElementById("chat-stream");
if (chatStream) {
    chatStream.scrollTop = chatStream.scrollHeight;
}

const chatComposer = document.getElementById("chat-composer");
const chatSend = document.getElementById("chat-send");
if (chatComposer && chatSend) {
    chatComposer.addEventListener("submit", () => {
        chatSend.classList.add("is-loading");
        chatSend.textContent = "Thinking...";
    });
}
