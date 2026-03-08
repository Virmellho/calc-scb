# ============================================================================
# 📄 ФАЙЛ: app.py
# КАЛЬКУЛЯТОР ОБОГРЕВА КАБЕЛЯ ПОБС-5Г (Версия 4.0 - Последовательное добавление жил)
# ============================================================================

import streamlit as st
import pandas as pd
import numpy as np
from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional
import warnings

warnings.filterwarnings('ignore')

# ============================================================================
# 🎨 НАСТРОЙКИ СТРАНИЦЫ
# ============================================================================

st.set_page_config(
    page_title="🔥 Калькулятор Обогрева Кабеля",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============================================================================
# 📊 КОНСТАНТЫ И СПРАВОЧНЫЕ ДАННЫЕ
# ============================================================================

@dataclass
class CableConfig:
    """Конфигурация кабеля"""
    n_forward: int  # nп - прямые жилы
    n_reverse: int  # nо - обратные жилы
    total_cores: int  # Всего жил
    k_coefficient: float  # Коэффициент K
    parallel_factor: float  # PF = (nп * nо) / (nп + nо)
    selection_order: int  # Порядок подбора (1, 2, 3...)


@dataclass
class TransformerConfig:
    """Конфигурация трансформатора ПОБС-5Г"""
    input_voltage: float
    output_voltage: float
    jumpers: str
    terminals: str
    base_length: float


# Таблица трансформатора (из Excel файла)
TRANSFORMER_TABLE = [
    TransformerConfig(200, 31.2, "II2-III1", "II1, III2", 167),
    TransformerConfig(200, 35.1, "II2-III1\nIII2-IV1", "II1, IV2", 309),
    TransformerConfig(200, 37.1, "II2-III1\nIII2-IV1", "II1, IV3", 381),
    TransformerConfig(200, 39.1, "II2-III1\nIII2-IV1\nIV3-V1", "II1, V2", 454),
    TransformerConfig(200, 40.1, "II2-III1\nIII2-IV1\nIV3-V1", "II1, V3", 490),
]

# Коэффициент K в зависимости от количества жил (из Excel)
K_COEFFICIENTS = {
    1: 0.21,
    2: 0.36,
    3: 0.57,
    4: 0.83,
    5: 1.1,
    6: 1.1,
    7: 1.1,
    8: 1.1,
    10: 1.1
}

# Доступные напряжения (из Excel)
VOLTAGES = [220, 210, 200, 190, 180, 170, 160, 150]

# Физические константы (из Excel формул)
RESISTANCE_PER_METER = 0.029  # Ом/м
TRANSFORMER_COEFF = 0.95
VOLTAGE_DROP_BASE = 26.6  # В (из формулы длины от ТО)


# ============================================================================
# 🧮 ФУНКЦИИ РАСЧЁТА
# ============================================================================

def generate_sequential_configurations(max_order: int = 10) -> List[CableConfig]:
    """
    Генерация конфигураций жил с последовательным добавлением начиная с обратной.

    Порядок добавления (согласно Excel):
    1. nп=1, nо=0 (1 жила) - только прямая
    2. nп=1, nо=1 (2 жилы) - добавляем обратную
    3. nп=2, nо=1 (3 жилы) - добавляем прямую
    4. nп=2, nо=2 (4 жилы) - добавляем обратную
    5. nп=3, nо=2 (5 жил) - добавляем прямую
    6. nп=3, nо=3 (6 жил) - добавляем обратную
    7. nп=4, nо=3 (7 жил) - добавляем прямую
    8. nп=4, nо=4 (8 жил) - добавляем обратную
    ... и так далее
    """
    configs = []

    # Начальная конфигурация: только 1 прямая жила
    configs.append(CableConfig(
        n_forward=1,
        n_reverse=0,
        total_cores=1,
        k_coefficient=K_COEFFICIENTS.get(1, 0.21),
        parallel_factor=0,  # Нет параллельного соединения
        selection_order=1
    ))

    # Последовательное добавление жил
    nп = 1
    nо = 0
    order = 2

    for i in range(1, max_order):
        if i % 2 == 1:
            # Нечётный шаг: добавляем обратную жилу
            nо += 1
        else:
            # Чётный шаг: добавляем прямую жилу
            nп += 1

        total = nп + nо
        if total > 10:  # Ограничение на макс. количество жил
            break

        k = K_COEFFICIENTS.get(total, 1.1)
        pf = (nп * nо) / (nп + nо) if (nп + nо) > 0 else 0

        configs.append(CableConfig(
            n_forward=nп,
            n_reverse=nо,
            total_cores=total,
            k_coefficient=k,
            parallel_factor=pf,
            selection_order=order
        ))
        order += 1

    return configs


def calculate_length_to_to(voltage: float, config: CableConfig, num_arrows: int = 1) -> float:
    """
    Расчёт длины до ТО по формуле из Excel:
    Length = ((220 - V) / (0.029 * K)) * PF
    """
    if voltage >= 220 or config.parallel_factor == 0:
        return 0
    numerator = 220 - voltage
    denominator = RESISTANCE_PER_METER * config.k_coefficient
    base_length = (numerator / denominator) * config.parallel_factor
    return base_length / num_arrows


def calculate_length_from_to(transformer_config: TransformerConfig,
                             config: CableConfig,
                             num_arrows: int = 1) -> float:
    """
    Расчёт длины от ТО по формуле из Excel:
    Length = ((Uвых - 26.6) / (0.029 * 0.95)) * PF
    """
    if config.parallel_factor == 0:
        return 0
    numerator = transformer_config.output_voltage - VOLTAGE_DROP_BASE
    denominator = RESISTANCE_PER_METER * TRANSFORMER_COEFF
    base_length = (numerator / denominator) * config.parallel_factor
    return base_length / num_arrows


def calculate_voltage_for_length(length: float, config: CableConfig, num_arrows: int = 1) -> float:
    """
    Обратный расчёт напряжения из длины (до ТО):
    V = 220 - (Length * 0.029 * K * num_arrows) / PF
    """
    if config.parallel_factor == 0:
        return 220
    voltage_drop = (length * RESISTANCE_PER_METER * config.k_coefficient * num_arrows) / config.parallel_factor
    return 220 - voltage_drop


def calculate_output_voltage_for_length(length: float, config: CableConfig, num_arrows: int = 1) -> float:
    """
    Обратный расчёт выходного напряжения трансформатора из длины (от ТО):
    Uвых = 26.6 + (Length * 0.029 * 0.95 * num_arrows) / PF
    """
    if config.parallel_factor == 0:
        return VOLTAGE_DROP_BASE
    voltage_add = (length * RESISTANCE_PER_METER * TRANSFORMER_COEFF * num_arrows) / config.parallel_factor
    return VOLTAGE_DROP_BASE + voltage_add


def find_best_config_to_to(length: float, num_arrows: int, tolerance: float = 15.0) -> Dict:
    """
    Подбор наилучшей конфигурации для кабеля ДО ТО
    """
    configs = generate_sequential_configurations()
    results = []

    for config in configs:
        for voltage in VOLTAGES:
            calc_length = calculate_length_to_to(voltage, config, num_arrows)
            error = abs(calc_length - length)

            results.append({
                'config': config,
                'voltage': voltage,
                'calc_length': calc_length,
                'error': error
            })

    results.sort(key=lambda x: x['error'])
    best_matches = [r for r in results if r['error'] <= tolerance]

    return {
        'best_match': results[0] if results else None,
        'all_matches': best_matches[:10],
        'total_variants': len(results)
    }


def find_best_config_from_to(length: float, num_arrows: int, tolerance: float = 15.0) -> Dict:
    """
    Подбор наилучшей конфигурации для кабеля ОТ ТО (с трансформатором)
    """
    configs = generate_sequential_configurations()
    results = []

    for config in configs:
        for trans_config in TRANSFORMER_TABLE:
            calc_length = calculate_length_from_to(trans_config, config, num_arrows)
            error = abs(calc_length - length)

            results.append({
                'config': config,
                'transformer': trans_config,
                'calc_length': calc_length,
                'error': error
            })

    results.sort(key=lambda x: x['error'])
    best_matches = [r for r in results if r['error'] <= tolerance]

    return {
        'best_match': results[0] if results else None,
        'all_matches': best_matches[:10],
        'total_variants': len(results)
    }


def calculate_per_arrow_config(total_config: CableConfig, num_arrows: int) -> CableConfig:
    """
    Расчёт конфигурации на одну стрелку
    """
    if num_arrows <= 1:
        return total_config

    n_forward_per_arrow = max(1, total_config.n_forward // num_arrows)
    n_reverse_per_arrow = max(1, total_config.n_reverse // num_arrows)
    total_per_arrow = n_forward_per_arrow + n_reverse_per_arrow
    k = K_COEFFICIENTS.get(total_per_arrow, 1.1)
    pf = (n_forward_per_arrow * n_reverse_per_arrow) / (n_forward_per_arrow + n_reverse_per_arrow) if (
                                                                                                                  n_forward_per_arrow + n_reverse_per_arrow) > 0 else 0

    return CableConfig(
        n_forward=n_forward_per_arrow,
        n_reverse=n_reverse_per_arrow,
        total_cores=total_per_arrow,
        k_coefficient=k,
        parallel_factor=pf,
        selection_order=total_config.selection_order
    )


# ============================================================================
# 🎨 CSS СТИЛИ
# ============================================================================

st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #FF4B4B;
        text-align: center;
        padding: 1rem 0;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #666;
        text-align: center;
        margin-bottom: 2rem;
    }
    .result-box {
        background-color: #f0f2f6;
        padding: 1.5rem;
        border-radius: 10px;
        border-left: 5px solid #FF4B4B;
        margin: 1rem 0;
    }
    .result-box-to {
        border-left-color: #007bff;
    }
    .result-box-from {
        border-left-color: #28a745;
    }
    .success-box {
        background-color: #d4edda;
        padding: 1rem;
        border-radius: 8px;
        border-left: 5px solid #28a745;
    }
    .warning-box {
        background-color: #fff3cd;
        padding: 1rem;
        border-radius: 8px;
        border-left: 5px solid #ffc107;
    }
    .info-box {
        background-color: #d1ecf1;
        padding: 1rem;
        border-radius: 8px;
        border-left: 5px solid #17a2b8;
    }
    .metric-card {
        background: white;
        padding: 1rem;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        text-align: center;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: bold;
        color: #FF4B4B;
    }
    .metric-label {
        font-size: 0.9rem;
        color: #666;
    }
    .arrow-badge {
        background-color: #007bff;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-weight: bold;
        display: inline-block;
        margin: 0.5rem;
    }
    .section-divider {
        border-top: 3px solid #FF4B4B;
        margin: 2rem 0;
        padding-top: 1rem;
    }
    .sequence-table {
        font-size: 0.9rem;
    }
    .sequence-table th {
        background-color: #FF4B4B;
        color: white;
    }
</style>
""", unsafe_allow_html=True)


# ============================================================================
# 🖥️ ИНТЕРФЕЙС ПРИЛОЖЕНИЯ
# ============================================================================

def main():
    # Заголовок
    st.markdown('<p class="main-header">🔥 Калькулятор Обогрева Кабеля ПОБС-5Г 🔥</p>',
                unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Версия 4.0 - Последовательное добавление жил (начиная с обратной)</p>',
                unsafe_allow_html=True)

    # Боковая панель
    with st.sidebar:
        st.header("⚙️ Настройки")

        tolerance_to = st.slider(
            "Допуск для кабеля до ТО (м)",
            min_value=5,
            max_value=50,
            value=15,
            step=5,
            help="Максимальная погрешность для участка до трансформатора"
        )

        tolerance_from = st.slider(
            "Допуск для кабеля от ТО (м)",
            min_value=5,
            max_value=50,
            value=15,
            step=5,
            help="Максимальная погрешность для участка от трансформатора"
        )

        max_configurations = st.slider(
            "Макс. количество конфигураций",
            min_value=5,
            max_value=15,
            value=10,
            step=1,
            help="Максимальное количество шагов подбора жил"
        )

        st.divider()

        st.header("📚 Справка")
        st.info("""
        **Порядок добавления жил:**
        1. nп=1, nо=0 (1 жила)
        2. nп=1, nо=1 (2 жилы) ← добавляем обратную
        3. nп=2, nо=1 (3 жилы) ← добавляем прямую
        4. nп=2, nо=2 (4 жилы) ← добавляем обратную
        5. nп=3, nо=2 (5 жил) ← добавляем прямую
        6. nп=3, nо=3 (6 жил) ← добавляем обратную
        ... и так далее
        """)

        st.divider()

        st.header("📊 Таблица напряжений (до ТО)")
        voltage_df = pd.DataFrame({
            'Напряжение, В': VOLTAGES,
            'Длина, м': [30, 302, 605, 907, 1210, 1512, 1815, 2117]
        })
        st.dataframe(voltage_df, hide_index=True, use_container_width=True)

        st.divider()

        st.header("🔌 Трансформатор ПОБС-5Г (от ТО)")
        trans_df = pd.DataFrame([
            {
                'Uвх': t.input_voltage,
                'Uвых': t.output_voltage,
                'Длина, м': t.base_length
            }
            for t in TRANSFORMER_TABLE
        ])
        st.dataframe(trans_df, hide_index=True, use_container_width=True)

    # Основная область
    st.header("📥 Ввод данных")

    # Ввод данных в три колонки
    col1, col2, col3 = st.columns(3)

    with col1:
        length_to_to = st.number_input(
            "📏 Длина кабеля ДО ТО (м)",
            min_value=0.0,
            max_value=5000.0,
            value=300.0,
            step=10.0,
            help="Расстояние от источника питания до трансформатора"
        )

    with col2:
        length_from_to = st.number_input(
            "📏 Длина кабеля ОТ ТО (м)",
            min_value=0.0,
            max_value=1000.0,
            value=200.0,
            step=10.0,
            help="Расстояние от трансформатора до стрелки"
        )

    with col3:
        num_arrows = st.number_input(
            "🔀 Количество стрелок",
            min_value=1,
            max_value=10,
            value=1,
            step=1,
            help="Количество стрелочных переводов для обогрева"
        )

    # Отображение бейджей количества стрелок
    if num_arrows > 1:
        st.markdown(f"""
        <div style="text-align: center; margin: 1rem 0;">
            <span class="arrow-badge">🔀 {num_arrows} стрелок</span>
            <span style="color: #666; margin-left: 1rem;">
                (параллельное подключение)
            </span>
        </div>
        """, unsafe_allow_html=True)

    # Кнопка расчёта
    st.divider()
    col1, col2, col3 = st.columns([2, 1, 2])
    with col2:
        calculate_btn = st.button("🧮 Рассчитать", type="primary", use_container_width=True)

    # Быстрые пресеты
    st.divider()
    st.header("📋 Быстрые пресеты")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        if st.button("🏭 1 стрелка\n300м / 200м", use_container_width=True):
            length_to_to = 300.0
            length_from_to = 200.0
            num_arrows = 1
            st.rerun()

    with col2:
        if st.button("🏭 2 стрелки\n400м / 250м", use_container_width=True):
            length_to_to = 400.0
            length_from_to = 250.0
            num_arrows = 2
            st.rerun()

    with col3:
        if st.button("🏭 3 стрелки\n500м / 300м", use_container_width=True):
            length_to_to = 500.0
            length_from_to = 300.0
            num_arrows = 3
            st.rerun()

    with col4:
        if st.button("🔄 Сбросить", use_container_width=True):
            length_to_to = 300.0
            length_from_to = 200.0
            num_arrows = 1
            st.rerun()

    # ========================================================================
    # 📊 ТАБЛИЦА ПОСЛЕДОВАТЕЛЬНОСТИ ДОБАВЛЕНИЯ ЖИЛ
    # ========================================================================

    st.divider()
    st.header("📋 Таблица последовательности добавления жил")
    st.markdown("""
    <div class="info-box">
    <strong>💡 Принцип подбора:</strong> Добавление числа прямых и обратных жил осуществляем 
    путём добавления по одной жиле, <strong>начиная с обратной</strong>.
    </div>
    """, unsafe_allow_html=True)

    # Генерация таблицы последовательности
    seq_configs = generate_sequential_configurations(max_configurations)
    seq_df = pd.DataFrame([
        {
            'Шаг': c.selection_order,
            'nп (прямые)': c.n_forward,
            'nо (обратные)': c.n_reverse,
            'Всего жил': c.total_cores,
            'Коэфф. K': c.k_coefficient,
            'PF': f"{c.parallel_factor:.3f}" if c.parallel_factor > 0 else "—"
        }
        for c in seq_configs
    ])

    st.dataframe(seq_df, hide_index=True, use_container_width=True, height=300)

    # ========================================================================
    # 🧮 РЕЗУЛЬТАТЫ РАСЧЁТА
    # ========================================================================

    if calculate_btn or length_to_to > 0 or length_from_to > 0:
        st.divider()

        with st.spinner("⏳ Выполняется расчёт..."):
            # Раздельный расчёт для до ТО и от ТО
            results_to = find_best_config_to_to(length_to_to, num_arrows, tolerance_to)
            results_from = find_best_config_from_to(length_from_to, num_arrows, tolerance_from)

        # ========================================================================
        # 📊 СЕКЦИЯ 1: КАБЕЛЬ ДО ТО
        # ========================================================================

        st.markdown('<div class="section-divider">', unsafe_allow_html=True)
        st.header("🔵 Кабель ДО трансформатора (ТО)")
        st.markdown(f"**Вводная длина:** {length_to_to} м | **Стрелок:** {num_arrows}")

        if results_to['best_match']:
            best_to = results_to['best_match']
            config_to = best_to['config']
            per_arrow_to = calculate_per_arrow_config(config_to, num_arrows)

            # Карточки с результатами
            col1, col2, col3, col4, col5 = st.columns(5)

            with col1:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #007bff;">{config_to.n_forward}</div>
                    <div class="metric-label">Прямые жилы (nп)</div>
                </div>
                """, unsafe_allow_html=True)

            with col2:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #007bff;">{config_to.n_reverse}</div>
                    <div class="metric-label">Обратные жилы (nо)</div>
                </div>
                """, unsafe_allow_html=True)

            with col3:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #007bff;">{best_to['voltage']} В</div>
                    <div class="metric-label">Напряжение</div>
                </div>
                """, unsafe_allow_html=True)

            with col4:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #007bff;">{config_to.total_cores}</div>
                    <div class="metric-label">Всего жил</div>
                </div>
                """, unsafe_allow_html=True)

            with col5:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #007bff;">{config_to.selection_order}</div>
                    <div class="metric-label">Шаг подбора</div>
                </div>
                """, unsafe_allow_html=True)

            # Детальная информация
            col1, col2 = st.columns(2)

            with col1:
                st.markdown('<div class="result-box result-box-to">', unsafe_allow_html=True)
                st.subheader("🔹 Конфигурация кабеля (ВСЕГО)")
                st.write(f"**Прямые жилы (nп):** {config_to.n_forward}")
                st.write(f"**Обратные жилы (nо):** {config_to.n_reverse}")
                st.write(f"**Всего жил:** {config_to.total_cores}")
                st.write(f"**Коэффициент K:** {config_to.k_coefficient}")
                st.write(
                    f"**Параллельный фактор:** {config_to.parallel_factor:.3f}" if config_to.parallel_factor > 0 else "**Параллельный фактор:** —")
                st.write(f"**Напряжение:** {best_to['voltage']} В")
                st.write(f"**Количество стрелок:** {num_arrows}")
                st.write(f"**Шаг подбора:** {config_to.selection_order}")
                st.markdown('</div>', unsafe_allow_html=True)

                if num_arrows > 1:
                    st.markdown('<div class="result-box result-box-to">', unsafe_allow_html=True)
                    st.subheader("🔹 Конфигурация на ОДНУ стрелку")
                    st.write(f"**Прямые жилы (nп):** {per_arrow_to.n_forward}")
                    st.write(f"**Обратные жилы (nо):** {per_arrow_to.n_reverse}")
                    st.write(f"**Всего жил:** {per_arrow_to.total_cores}")
                    st.info(f"💡 Жилы распределяются между {num_arrows} стрелками")
                    st.markdown('</div>', unsafe_allow_html=True)

            with col2:
                st.markdown('<div class="result-box result-box-to">', unsafe_allow_html=True)
                st.subheader("📏 Параметры участка")
                st.write(f"**Вводная длина:** {length_to_to} м")
                st.write(f"**Расчётная длина:** {best_to['calc_length']:.1f} м")
                st.write(f"**Погрешность:** {best_to['error']:.1f} м")

                calc_voltage = calculate_voltage_for_length(length_to_to, config_to, num_arrows)
                st.write(f"**Расчётное напряжение:** {calc_voltage:.1f} В")
                st.write(f"**Стандартное напряжение:** {best_to['voltage']} В")
                st.markdown('</div>', unsafe_allow_html=True)

            # Статус
            if best_to['error'] < tolerance_to:
                st.success(f"✅ Конфигурация для кабеля до ТО найдена (погрешность {best_to['error']:.1f} м)")
            else:
                st.warning(f"⚠️ Погрешность превышает допуск ({best_to['error']:.1f} м > {tolerance_to} м)")

            # Альтернативные варианты
            if len(results_to['all_matches']) > 1:
                with st.expander("🔄 Альтернативные варианты (до ТО)"):
                    alt_df = pd.DataFrame([
                        {
                            'Шаг': r['config'].selection_order,
                            'nп': r['config'].n_forward,
                            'nо': r['config'].n_reverse,
                            'Всего': r['config'].total_cores,
                            'Напряжение, В': r['voltage'],
                            'Длина, м': f"{r['calc_length']:.1f}",
                            'Погрешность, м': f"{r['error']:.1f}"
                        }
                        for r in results_to['all_matches'][1:6]
                    ])
                    st.dataframe(alt_df, hide_index=True, use_container_width=True)

        else:
            st.error("❌ Не найдено подходящей конфигурации для кабеля до ТО!")

        # ========================================================================
        # 📊 СЕКЦИЯ 2: КАБЕЛЬ ОТ ТО
        # ========================================================================

        st.markdown('<div class="section-divider">', unsafe_allow_html=True)
        st.header("🟢 Кабель ОТ трансформатора (ТО) до стрелки")
        st.markdown(f"**Вводная длина:** {length_from_to} м | **Стрелок:** {num_arrows}")

        if results_from['best_match']:
            best_from = results_from['best_match']
            config_from = best_from['config']
            trans_from = best_from['transformer']
            per_arrow_from = calculate_per_arrow_config(config_from, num_arrows)

            # Карточки с результатами
            col1, col2, col3, col4, col5 = st.columns(5)

            with col1:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #28a745;">{config_from.n_forward}</div>
                    <div class="metric-label">Прямые жилы (nп)</div>
                </div>
                """, unsafe_allow_html=True)

            with col2:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #28a745;">{config_from.n_reverse}</div>
                    <div class="metric-label">Обратные жилы (nо)</div>
                </div>
                """, unsafe_allow_html=True)

            with col3:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #28a745;">{trans_from.output_voltage} В</div>
                    <div class="metric-label">Выходное U</div>
                </div>
                """, unsafe_allow_html=True)

            with col4:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #28a745;">{config_from.total_cores}</div>
                    <div class="metric-label">Всего жил</div>
                </div>
                """, unsafe_allow_html=True)

            with col5:
                st.markdown(f"""
                <div class="metric-card">
                    <div class="metric-value" style="color: #28a745;">{config_from.selection_order}</div>
                    <div class="metric-label">Шаг подбора</div>
                </div>
                """, unsafe_allow_html=True)

            # Детальная информация
            col1, col2 = st.columns(2)

            with col1:
                st.markdown('<div class="result-box result-box-from">', unsafe_allow_html=True)
                st.subheader("🔹 Конфигурация кабеля (ВСЕГО)")
                st.write(f"**Прямые жилы (nп):** {config_from.n_forward}")
                st.write(f"**Обратные жилы (nо):** {config_from.n_reverse}")
                st.write(f"**Всего жил:** {config_from.total_cores}")
                st.write(f"**Коэффициент K:** {config_from.k_coefficient}")
                st.write(
                    f"**Параллельный фактор:** {config_from.parallel_factor:.3f}" if config_from.parallel_factor > 0 else "**Параллельный фактор:** —")
                st.write(f"**Количество стрелок:** {num_arrows}")
                st.write(f"**Шаг подбора:** {config_from.selection_order}")
                st.markdown('</div>', unsafe_allow_html=True)

                if num_arrows > 1:
                    st.markdown('<div class="result-box result-box-from">', unsafe_allow_html=True)
                    st.subheader("🔹 Конфигурация на ОДНУ стрелку")
                    st.write(f"**Прямые жилы (nп):** {per_arrow_from.n_forward}")
                    st.write(f"**Обратные жилы (nо):** {per_arrow_from.n_reverse}")
                    st.write(f"**Всего жил:** {per_arrow_from.total_cores}")
                    st.info(f"💡 Жилы распределяются между {num_arrows} стрелками")
                    st.markdown('</div>', unsafe_allow_html=True)

            with col2:
                st.markdown('<div class="result-box result-box-from">', unsafe_allow_html=True)
                st.subheader("🔌 Трансформатор ПОБС-5Г")
                st.write(f"**Входное напряжение:** {trans_from.input_voltage} В")
                st.write(f"**Выходное напряжение:** {trans_from.output_voltage} В")
                st.write(f"**Перемычки:** {trans_from.jumpers.replace(chr(10), ' ')}")
                st.write(f"**Выводы:** {trans_from.terminals}")
                st.write(f"**Базовая длина:** {trans_from.base_length} м")
                st.markdown('</div>', unsafe_allow_html=True)

                st.markdown('<div class="result-box result-box-from">', unsafe_allow_html=True)
                st.subheader("📏 Параметры участка")
                st.write(f"**Вводная длина:** {length_from_to} м")
                st.write(f"**Расчётная длина:** {best_from['calc_length']:.1f} м")
                st.write(f"**Погрешность:** {best_from['error']:.1f} м")

                calc_out_voltage = calculate_output_voltage_for_length(length_from_to, config_from, num_arrows)
                st.write(f"**Расчётное Uвых:** {calc_out_voltage:.1f} В")
                st.markdown('</div>', unsafe_allow_html=True)

            # Статус
            if best_from['error'] < tolerance_from:
                st.success(f"✅ Конфигурация для кабеля от ТО найдена (погрешность {best_from['error']:.1f} м)")
            else:
                st.warning(f"⚠️ Погрешность превышает допуск ({best_from['error']:.1f} м > {tolerance_from} м)")

            # Альтернативные варианты
            if len(results_from['all_matches']) > 1:
                with st.expander("🔄 Альтернативные варианты (от ТО)"):
                    alt_df = pd.DataFrame([
                        {
                            'Шаг': r['config'].selection_order,
                            'nп': r['config'].n_forward,
                            'nо': r['config'].n_reverse,
                            'Всего': r['config'].total_cores,
                            'Uвых, В': r['transformer'].output_voltage,
                            'Длина, м': f"{r['calc_length']:.1f}",
                            'Погрешность, м': f"{r['error']:.1f}"
                        }
                        for r in results_from['all_matches'][1:6]
                    ])
                    st.dataframe(alt_df, hide_index=True, use_container_width=True)

        else:
            st.error("❌ Не найдено подходящей конфигурации для кабеля от ТО!")

        # ========================================================================
        # 📊 СЕКЦИЯ 3: СРАВНЕНИЕ И РЕКОМЕНДАЦИИ
        # ========================================================================

        st.markdown('<div class="section-divider">', unsafe_allow_html=True)
        st.header("📋 Сводная таблица конфигураций")

        if results_to['best_match'] and results_from['best_match']:
            comparison_df = pd.DataFrame({
                'Параметр': [
                    'Шаг подбора',
                    'Прямые жилы (nп)',
                    'Обратные жилы (nо)',
                    'Всего жил',
                    'Напряжение, В',
                    'Длина (ввод), м',
                    'Длина (расчёт), м',
                    'Погрешность, м'
                ],
                'До ТО': [
                    config_to.selection_order,
                    config_to.n_forward,
                    config_to.n_reverse,
                    config_to.total_cores,
                    best_to['voltage'],
                    length_to_to,
                    f"{best_to['calc_length']:.1f}",
                    f"{best_to['error']:.1f}"
                ],
                'От ТО': [
                    config_from.selection_order,
                    config_from.n_forward,
                    config_from.n_reverse,
                    config_from.total_cores,
                    trans_from.output_voltage,
                    length_from_to,
                    f"{best_from['calc_length']:.1f}",
                    f"{best_from['error']:.1f}"
                ]
            })

            st.dataframe(comparison_df, hide_index=True, use_container_width=True)

            # Рекомендации
            st.divider()
            st.header("💡 Рекомендации")

            if config_to.total_cores == config_from.total_cores:
                st.success("""
                ### ✅ Единая конфигурация кабеля
                Количество жил для обоих участков совпадает!
                Можно использовать один тип кабеля на всём протяжении.
                """)
            else:
                st.warning(f"""
                ### ⚠️ Разная конфигурация кабеля
                - **До ТО:** {config_to.total_cores} жил (шаг {config_to.selection_order}: {config_to.n_forward}п + {config_to.n_reverse}о)
                - **От ТО:** {config_from.total_cores} жил (шаг {config_from.selection_order}: {config_from.n_forward}п + {config_from.n_reverse}о)

                Рекомендуется использовать разные кабели для каждого участка
                или выбрать компромиссную конфигурацию из альтернативных вариантов.
                """)

            # Схема подключения
            st.divider()
            st.header("🔌 Схема подключения")

            st.write(f"""
            ```
            ┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
            │  Источник 220В  │──────│  Трансформатор  │──────│   Стрелка(и)    │
            │                 │  ДО  │     ПОБС-5Г     │  ОТ  │                 │
            └─────────────────┘  ТО  └─────────────────┘  ТО  └─────────────────┘
                  │                      │                      │
                  │  {config_to.total_cores} жил (шаг {config_to.selection_order})         │  {config_from.total_cores} жил (шаг {config_from.selection_order})
                  │  {best_to['voltage']} В                     │  {trans_from.output_voltage} В
                  │  {length_to_to} м                          │  {length_from_to} м
                  │                      │                      │
            ```
            """)

            if num_arrows > 1:
                st.info(f"""
                **Для {num_arrows} стрелок:**
                - Кабель до ТО: {config_to.n_forward} прямых + {config_to.n_reverse} обратных = {config_to.total_cores} жил (всего)
                - Кабель от ТО: {config_from.n_forward} прямых + {config_from.n_reverse} обратных = {config_from.total_cores} жил (всего)
                - На каждую стрелку распределяется равномерно
                """)

        else:
            st.warning("⚠️ Невозможно создать сводную таблицу - найдены не все конфигурации")

    # Footer
    st.divider()
    st.markdown("""
    <div style="text-align: center; color: #666; padding: 1rem;">
        <p>🔥 Калькулятор обогрева кабеля ПОБС-5Г | Версия 4.0</p>
        <p>Расчёт основан на формулах из Excel-файла "Калькулятор обогрева.xlsx"</p>
        <p><strong>Принцип подбора жил:</strong> Добавление по одной жиле, начиная с обратной</p>
    </div>
    """, unsafe_allow_html=True)


# ============================================================================
# 🚀 ЗАПУСК ПРИЛОЖЕНИЯ
# ============================================================================

if __name__ == "__main__":
    main()
