import streamlit as st

# Настройка страницы
st.set_page_config(
    page_title="Калькулятор кабеля СЦБ",
    page_icon="❄️",
    layout="centered"
)

# Заголовок
st.title("❄️ Калькулятор кабеля СЦБ")
st.markdown("**Расчет жильности и падения напряжения для обогрева стрелок**")
st.markdown("---")

# Ввод данных
st.header("📐 Введите параметры:")

# Количество стрелок
num_switches = st.number_input(
    "Количество стрелок:",
    min_value=1,
    max_value=50,
    value=5,
    step=1,
    help="Сколько стрелок нужно обогреть"
)

# Расстояние до трансформатора
distance_to_transformer = st.number_input(
    "Расстояние до трансформатора (км):",
    min_value=0.0,
    max_value=20.0,
    value=2.0,
    step=0.01,
    format="%.2f",
    help="Расстояние от пункта питания до трансформатора (можно вводить от 0 км)"
)

# Расстояние от трансформатора до стрелки
distance_to_switch = st.number_input(
    "Расстояние от трансформатора до стрелки (км):",
    min_value=0.0,
    max_value=10.0,
    value=1.0,
    step=0.01,
    format="%.2f",
    help="Расстояние от трансформатора до самой удаленной стрелки (можно вводить от 0 км)"
)

# Напряжение питания
voltage_supply = st.selectbox(
    "Напряжение питания обогрева:",
    [220, 110],
    index=0,
    format_func=lambda x: f"{x} В"
)

# Ток обогрева одной стрелки
current_per_switch = st.number_input(
    "Ток обогрева одной стрелки (А):",
    min_value=0.0,
    max_value=20.0,
    value=7.0,
    step=0.1,
    format="%.1f",
    help="Номинальный ток для обогрева одной стрелки"
)

# Резерв жил
reserve_percent = st.slider(
    "Резерв жил (%):",
    min_value=0,
    max_value=50,
    value=20,
    step=5,
    help="Процент резервных жил для надежности"
)

# Кнопка расчета
st.markdown("---")
if st.button("🧮 Рассчитать", use_container_width=True, type="primary"):

    st.header("📊 Результаты расчета")

    # ==================== РАСЧЕТ ЖИЛ ====================

    # Жилы для обогрева (2 жилы на стрелку - туда и обратно)
    heating_wires = num_switches * 2

    # Жилы для управления (1 жила на стрелку)
    control_wires = num_switches

    # Жилы для сигнализации и контроля
    signal_wires = 4

    # Итого рабочих жил
    total_working_wires = heating_wires + control_wires + signal_wires

    # Резервные жилы
    reserve_wires = int(total_working_wires * reserve_percent / 100)

    # Общее количество жил
    total_wires = total_working_wires + reserve_wires

    # ==================== РАСЧЕТ НАПРЯЖЕНИЯ ====================

    # Погонное сопротивление жилы 0.9 мм² (Ом/км)
    resistance_per_km = 28.5

    # Общий ток всех стрелок
    total_current = num_switches * current_per_switch

    # Сопротивление участка до трансформатора (Ом)
    # Для обогрева используется 2 жилы параллельно (туда и обратно)
    # Поэтому сопротивление линии = (длина × r) / 2
    resistance_section1 = (distance_to_transformer * resistance_per_km) / 2 if distance_to_transformer > 0 else 0

    # Сопротивление участка от трансформатора до стрелки (Ом)
    resistance_section2 = (distance_to_switch * resistance_per_km) / 2 if distance_to_switch > 0 else 0

    # Общее сопротивление линии
    total_resistance = resistance_section1 + resistance_section2

    # Падение напряжения на участке до трансформатора (В)
    voltage_drop_section1 = total_current * resistance_section1 if distance_to_transformer > 0 else 0

    # Падение напряжения на участке до стрелки (В)
    voltage_drop_section2 = current_per_switch * resistance_section2 if distance_to_switch > 0 else 0

    # Общее падение напряжения (В)
    total_voltage_drop = voltage_drop_section1 + voltage_drop_section2

    # Напряжение на стрелке
    voltage_at_switch = voltage_supply - total_voltage_drop if voltage_supply > 0 else 0

    # Процент падения напряжения
    voltage_drop_percent = (
                                       total_voltage_drop / voltage_supply) * 100 if voltage_supply > 0 and voltage_supply != 0 else 0

    # ==================== ВЫВОД РЕЗУЛЬТАТОВ ====================

    # Основной результат - жильность
    st.success(f"✅ **Требуемая жильность кабеля: {total_wires} жил**")

    # Рекомендация кабеля
    if total_wires <= 7:
        cable_type = "МКС 7×0.9"
    elif total_wires <= 14:
        cable_type = "МКС 14×0.9"
    elif total_wires <= 19:
        cable_type = "МКС 19×0.9"
    elif total_wires <= 27:
        cable_type = "МКС 27×0.9"
    elif total_wires <= 37:
        cable_type = "МКС 37×0.9"
    elif total_wires <= 52:
        cable_type = "МКС 52×0.9"
    elif total_wires <= 61:
        cable_type = "МКС 61×0.9"
    elif total_wires <= 84:
        cable_type = "МКС 84×0.9"
    else:
        cable_type = f"Составной кабель ({total_wires} жил)"

    st.info(f"📌 **Рекомендуемый кабель: {cable_type}**")

    st.markdown("---")

    # Электрические параметры
    st.subheader("⚡ Электрические параметры:")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            label="Напряжение питания",
            value=f"{voltage_supply} В"
        )

    with col2:
        st.metric(
            label="Общий ток",
            value=f"{total_current:.1f} А"
        )

    with col3:
        st.metric(
            label="Сопротивление линии",
            value=f"{total_resistance:.2f} Ом"
        )

    st.markdown("---")

    # Падение напряжения
    st.subheader("📉 Падение напряжения:")

    drop_col1, drop_col2, drop_col3 = st.columns(3)

    with drop_col1:
        if distance_to_transformer > 0:
            st.metric(
                label="До трансформатора",
                value=f"{voltage_drop_section1:.1f} В",
                delta=f"{(voltage_drop_section1 / voltage_supply) * 100:.1f}%" if voltage_supply > 0 else "0.0%"
            )
        else:
            st.metric(
                label="До трансформатора",
                value="0.0 В",
                delta="0.0%"
            )

    with drop_col2:
        if distance_to_switch > 0:
            st.metric(
                label="До стрелки",
                value=f"{voltage_drop_section2:.1f} В",
                delta=f"{(voltage_drop_section2 / voltage_supply) * 100:.1f}%" if voltage_supply > 0 else "0.0%"
            )
        else:
            st.metric(
                label="До стрелки",
                value="0.0 В",
                delta="0.0%"
            )

    with drop_col3:
        st.metric(
            label="Итого",
            value=f"{total_voltage_drop:.1f} В",
            delta=f"{voltage_drop_percent:.1f}%"
        )

    st.markdown("---")

    # Напряжение на стрелке
    st.subheader("🔌 Напряжение на стрелке:")

    if current_per_switch == 0:
        st.info(f"ℹ️ {voltage_supply:.1f} В — ток обогрева равен 0 А")
    elif voltage_at_switch >= voltage_supply * 0.85:
        st.success(f"✅ {voltage_at_switch:.1f} В — достаточно для эффективного обогрева")
    elif voltage_at_switch >= voltage_supply * 0.75:
        st.warning(f"⚠️ {voltage_at_switch:.1f} В — близко к минимальному пределу")
    else:
        st.error(f"❌ {voltage_at_switch:.1f} В — недостаточно для обогрева!")

    st.markdown("---")

    # Детальный расчет жил
    st.subheader("🧵 Детальный расчет жил:")

    wires_data = {
        "Назначение": ["Обогрев", "Управление", "Сигнализация", "Рабочие жилы", "Резерв", "Итого"],
        "Количество": [
            f"{heating_wires} шт (2×{num_switches})",
            f"{control_wires} шт (1×{num_switches})",
            f"{signal_wires} шт",
            f"{total_working_wires} шт",
            f"{reserve_wires} шт ({reserve_percent}%)",
            f"**{total_wires} жил**"
        ]
    }

    st.table(wires_data)

    st.markdown("---")

    # Предупреждения
    if current_per_switch == 0:
        st.info("ℹ️ **Ток обогрева равен 0 А** — падение напряжения отсутствует")
    elif voltage_drop_percent > 15:
        st.error("""
        ⚠️ **КРИТИЧЕСКОЕ ПАДЕНИЕ НАПРЯЖЕНИЯ!**

        Падение напряжения превышает 15%. Рекомендуется:
        - Увеличить сечение кабеля
        - Установить дополнительный трансформатор ближе к стрелкам
        - Разделить линию на несколько участков
        """)
    elif voltage_drop_percent > 10:
        st.warning("""
        ⚠️ **Значительное падение напряжения**

        Падение напряжения >10%. Рассмотрите возможность:
        - Увеличения сечения кабеля до 1.2 мм²
        - Сокращения длины кабельной линии
        """)

    # Сохранение результатов
    st.markdown("---")
    report_text = f"""
КАЛЬКУЛЯТОР КАБЕЛЯ СЦБ - ОБОГРЕВ СТРЕЛОК
========================================

ИСХОДНЫЕ ДАННЫЕ:
- Количество стрелок: {num_switches} шт
- Расстояние до трансформатора: {distance_to_transformer:.2f} км ({distance_to_transformer * 1000:.0f} м)
- Расстояние до стрелки: {distance_to_switch:.2f} км ({distance_to_switch * 1000:.0f} м)
- Напряжение питания: {voltage_supply} В
- Ток одной стрелки: {current_per_switch:.1f} А
- Резерв жил: {reserve_percent}%

РАСЧЕТ ЖИЛ:
- Обогрев: {heating_wires} шт (2 жилы на стрелку)
- Управление: {control_wires} шт (1 жила на стрелку)
- Сигнализация: {signal_wires} шт
- Рабочие жилы: {total_working_wires} шт
- Резерв: {reserve_wires} шт
- ИТОГО: {total_wires} жил

ЭЛЕКТРИЧЕСКИЕ ПАРАМЕТРЫ:
- Погонное сопротивление: 28.5 Ом/км (жилы 0.9 мм²)
- Общий ток: {total_current:.1f} А
- Сопротивление до трансформатора: {resistance_section1:.2f} Ом
- Сопротивление до стрелки: {resistance_section2:.2f} Ом
- Падение напряжения до трансформатора: {voltage_drop_section1:.1f} В
- Падение напряжения до стрелки: {voltage_drop_section2:.1f} В
- Общее падение напряжения: {total_voltage_drop:.1f} В ({voltage_drop_percent:.1f}%)
- Напряжение на стрелке: {voltage_at_switch:.1f} В

РЕКОМЕНДУЕМЫЙ КАБЕЛЬ: {cable_type}

Примечание: Расчет выполнен по нормам СЦБ. Для проектной документации
требуется проверка по официальным методикам и нормативам.
    """

    st.download_button(
        label="📄 Скачать отчет",
        data=report_text,
        file_name=f"расчет_СЦБ_{num_switches}стрелок.txt",
        mime="text/plain",
        use_container_width=True
    )

# Справка
with st.expander("ℹ️ Методика расчета"):
    st.markdown("""
    ### Расчет жильности:
    - **Обогрев:** 2 жилы на каждую стрелку (туда и обратно)
    - **Управление:** 1 жила на каждую стрелку
    - **Сигнализация:** 4 жилы (общие для всей линии)
    - **Резерв:** 15-25% от рабочих жил

    **Формула:** `Жилы = (Стрелки × 3) + 4 + Резерв`

    ### Расчет падения напряжения:
    - **Погонное сопротивление** жилы 0.9 мм²: 28.5 Ом/км
    - **Сопротивление линии** (двухпроводной): `R = (L × r) / 2`
      - `L` — длина участка (км)
      - `r` — погонное сопротивление (28.5 Ом/км)
    - **Падение напряжения:** `ΔU = I × R`
    - **Напряжение на стрелке:** `U_стрелки = U_пит - ΔU`

    ### Нормы:
    - Допустимое падение напряжения: ≤10%
    - Минимальное напряжение на стрелке: ≥85% от номинального
    - Ток обогрева одной стрелки: 5-10 А (в зависимости от типа)
    """)

st.markdown("---")
st.markdown("© 2026 Калькулятор кабеля СЦБ | Обогрев стрелок | Для инженеров СЦБ")