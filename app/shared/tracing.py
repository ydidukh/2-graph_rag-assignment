"""
Tracing helpers

Provides OpenTelemetry tracing with Azure Application Insights.

"""
import inspect
from functools import wraps

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter
from opentelemetry.instrumentation.langchain import LangchainInstrumentor

from .config import TRACING_ENABLED, APPLICATIONINSIGHTS_CONNECTION_STRING

# Module state
_trace_provider = None
_initialized = False


def configure_tracing(
    connection_string: str = None,
    service_name: str = "my-app",
    enable_langchain: bool = True,
) -> bool:
    """
    Configure OpenTelemetry tracing with Azure Application Insights.
    
    Args:
        connection_string: Azure Application Insights connection string.
                          Falls back to APPLICATIONINSIGHTS_CONNECTION_STRING env var.
        service_name: Name of the service for tracing.
        enable_langchain: Whether to auto-instrument LangChain calls.
    
    Returns:
        True if tracing was configured successfully, False otherwise.
    """
    if not TRACING_ENABLED:
        return False

    global _trace_provider, _initialized
    
    if _initialized:
        return True
    
    conn_str = connection_string or APPLICATIONINSIGHTS_CONNECTION_STRING
    
    if not conn_str:
        print("Tracing disabled: No connection string provided")
        return False
    
    try:
        # Configure tracer provider
        provider = TracerProvider()
        exporter = AzureMonitorTraceExporter(connection_string=conn_str)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        _trace_provider = provider
        
        # Auto-instrument LangChain
        if enable_langchain:
            LangchainInstrumentor().instrument()
        
        _initialized = True
        print(f"Tracing enabled: {conn_str[:50]}...")
        return True
        
    except Exception as e:
        print(f"Tracing setup failed: {e}")
        return False


def flush_traces():
    """Flush pending traces to Azure. Call before app exit."""
    if _trace_provider:
        _trace_provider.force_flush()
        print("Traces flushed")


def get_tracer(name: str = __name__):
    """Get a tracer instance."""
    return trace.get_tracer(name)


def traced(name: str = None, output: bool = False):
    """
    Decorator that creates a span and auto-captures function arguments.
    
    Usage:
        @traced()
        def my_function(arg1, arg2):
            ...
            
        @traced("custom_name")
        def another_function(arg1):
            ...
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            tracer = trace.get_tracer(func.__module__)
            span_name = name or func.__name__
            
            with tracer.start_as_current_span(span_name) as span:
                # Auto-capture function arguments
                sig = inspect.signature(func)
                bound = sig.bind(*args, **kwargs)
                bound.apply_defaults()
                
                for param_name, value in bound.arguments.items():
                    if value is None:
                        continue
                    if isinstance(value, (str, int, float, bool)):
                        span.set_attribute(f"input.{param_name}", value)
                    else:
                        span.set_attribute(f"input.{param_name}", str(value))
                
                result = func(*args, **kwargs)
                
                # Auto-capture result metadata
                if isinstance(result, dict):
                    for key, value in result.items():
                        if isinstance(value, str):
                            span.set_attribute(f"output.{key}_length", len(value))
                        elif isinstance(value, list):
                            span.set_attribute(f"output.{key}_count", len(value))
                elif isinstance(result, list):
                    span.set_attribute("output.count", len(result))
                
                if output and result is not None:
                    # Convert to string since attributes must be primitive types
                    span.set_attribute("output", str(result)[:4000])
                    
                return result
        return wrapper
    return decorator
