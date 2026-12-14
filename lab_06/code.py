
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.interpolate import CubicSpline

# Опорные точки траектории
t = np.array([0.0, 1.0, 2.5, 4.0, 5.5, 7.0])          # время, с
X = np.array([0.10, 0.25, 0.45, 0.40, 0.20, 0.05])    # координата X, м
Y = np.array([0.00, 0.15, 0.10, -0.20, -0.15, 0.00])  # координата Y, м

# 1. Кубические сплайны со связыванием нулевых граничных скоростей
cs_x = CubicSpline(t, X, bc_type='clamped')
cs_y = CubicSpline(t, Y, bc_type='clamped')

# 2. Профили скорости и ускорения через производные сплайна
t_dense = np.linspace(t[0], t[-1], 1000)
x_s, y_s = cs_x(t_dense), cs_y(t_dense)
vx, vy = cs_x(t_dense, 1), cs_y(t_dense, 1)
ax_, ay_ = cs_x(t_dense, 2), cs_y(t_dense, 2)
v_full = np.hypot(vx, vy)                 # модуль скорости V(t)
a_full = np.sqrt(ax_**2 + ay_**2)         # полное ускорение a_full(t)

# Числовые характеристики
i_v, i_a = np.argmax(v_full), np.argmax(a_full)
print("Скорость на границах: Vx(0)={:.6f}, Vy(0)={:.6f}, Vx(T)={:.6f}, Vy(T)={:.6f}".format(
    vx[0], vy[0], vx[-1], vy[-1]))
print("V_max = {:.4f} м/с при t = {:.3f} с".format(v_full[i_v], t_dense[i_v]))
print("a_max = {:.4f} м/с^2 при t = {:.3f} с".format(a_full[i_a], t_dense[i_a]))
print("Положение в узлах (проверка): ", np.allclose(cs_x(t), X), np.allclose(cs_y(t), Y))
dx, dy = np.diff(x_s), np.diff(y_s)
print("Длина траектории L = {:.4f} м".format(np.sum(np.hypot(dx, dy))))
for ti in t:
    print("t={:.1f}: V={:.4f}, a={:.4f}".format(ti, np.hypot(cs_x(ti,1), cs_y(ti,1)),
          np.hypot(cs_x(ti,2), cs_y(ti,2))))

# 3. Графики
fig = plt.figure(figsize=(12, 9))
g = fig.add_gridspec(2, 2)
a0 = fig.add_subplot(g[0, :])
a0.plot(x_s, y_s, 'b-', lw=2, label='Сплайн-траектория схвата')
a0.plot(X, Y, 'ro', ms=8, label='Ключевые точки')
offsets = [(10, -16), (8, 8), (8, 8), (8, 8), (8, 8), (-62, 8)]  # смещения подписей
for i, (xi, yi, ti) in enumerate(zip(X, Y, t)):
    a0.annotate(f'P{i} (t={ti} с)', (xi, yi), textcoords='offset points', xytext=offsets[i], fontsize=9)
a0.set_title('Плоская траектория схвата манипулятора в координатах X–Y')
a0.set_xlabel('X, м'); a0.set_ylabel('Y, м'); a0.grid(True); a0.legend(); a0.axis('equal')
a1 = fig.add_subplot(g[1, 0])
a1.plot(t_dense, v_full, 'g-', lw=2, label='V(t)')
a1.plot(t_dense[i_v], v_full[i_v], 'ks', label=f'V_max = {v_full[i_v]:.3f} м/с')
a1.set_title('Модуль скорости схвата V(t)'); a1.set_xlabel('t, с'); a1.set_ylabel('V, м/с')
a1.grid(True); a1.legend()
a2 = fig.add_subplot(g[1, 1])
a2.plot(t_dense, a_full, 'm-', lw=2, label='a_full(t)')
a2.plot(t_dense[i_a], a_full[i_a], 'ks', label=f'a_max = {a_full[i_a]:.3f} м/с²')
a2.set_title('Полное ускорение схвата a_full(t)'); a2.set_xlabel('t, с'); a2.set_ylabel('a, м/с²')
a2.grid(True); a2.legend()
plt.tight_layout()
plt.savefig('lab6_variant5.png', dpi=150)
